"""P1.2 sizing harness — turns a Compose stack plus the Locust load into the
measured dataset behind `docs/self-hosting/size-and-cost/sizing.md`.

It measures what an operator has to buy: cold start, resident memory per
service, sustained throughput per vCPU, the p95 latency knee, and how fast the
databases and the object store grow per thousand runs.

    # flagship (4-container) shape
    uv run --with locust --with httpx python deploy/load/sizing.py --shape all-in-one

    # six-service split on one Docker host
    uv run --with locust --with httpx python deploy/load/sizing.py --shape scale

Each run writes `deploy/load/results/sizing-<shape>-<timestamp>.json`. Nothing
here is destructive to anything outside the Compose project it boots, but it
*does* `docker compose down -v` that project at the start of a cold-start
measurement — the volumes it removes are the ones it created.

Every number is stamped with the hardware it came from: sizing figures without
their reference machine are folklore.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
COMPOSE_DIR = REPO / "deploy" / "docker"
RESULTS = Path(__file__).resolve().parent / "results"
HOST = os.environ.get("TAMTREE_SIZING_HOST", "http://localhost:8000")

# Load steps for the p95 knee. Each step is a full Locust run at that user
# count; the knee is the first step whose p95 exceeds the budget.
KNEE_STEPS = [25, 50, 100, 150, 200, 300, 400]
STEP_DURATION = os.environ.get("TAMTREE_SIZING_STEP", "90s")
SETTLE_S = 20


def sh(cmd: list[str], *, cwd: Path | None = None, check: bool = True, quiet: bool = False) -> str:
    """Run a command and return stdout. Compose is chatty on stderr even when
    healthy, so stderr is kept separate and only surfaced on failure."""
    if not quiet:
        print(f"  $ {' '.join(cmd)}", flush=True)
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed ({proc.returncode}):\n{proc.stderr[-2000:]}")
    return proc.stdout


def compose(shape: str) -> list[str]:
    base = ["docker", "compose", "-f", "docker-compose.yml"]
    if shape == "scale":
        base += ["-f", "docker-compose.scale.yml"]
    return base


# ---------------------------------------------------------------- environment


def reference_machine() -> dict:
    """The hardware stamp. A sizing table whose reference machine is unrecorded
    cannot be reproduced or corrected, so this is not optional metadata."""
    info: dict[str, object] = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "arch": platform.machine(),
    }
    if sys.platform == "darwin":
        for key, label in (
            ("machdep.cpu.brand_string", "cpu"),
            ("hw.ncpu", "host_cpus"),
            ("hw.memsize", "host_memory_bytes"),
        ):
            out = sh(["sysctl", "-n", key], check=False, quiet=True).strip()
            if out:
                info[label] = int(out) if out.isdigit() else out
    docker = sh(
        ["docker", "info", "--format", "{{.ServerVersion}}|{{.NCPU}}|{{.MemTotal}}|{{.Driver}}"],
        quiet=True,
    ).strip()
    if docker:
        version, ncpu, memtotal, driver = docker.split("|")
        info |= {
            "docker_version": version,
            "docker_vm_cpus": int(ncpu),
            "docker_vm_memory_bytes": int(memtotal),
            "docker_storage_driver": driver,
        }
    info["compose_version"] = sh(["docker", "compose", "version"], quiet=True).strip()
    return info


# ------------------------------------------------------------------ measuring


@dataclass
class ContainerSample:
    """One `docker stats` row. Memory is the number that decides instance size,
    so it is kept in bytes and converted once, at the end."""

    name: str
    cpu_pct: float
    mem_bytes: float


@dataclass
class Stats:
    samples: dict[str, list[float]] = field(default_factory=dict)

    def add(self, sample: ContainerSample) -> None:
        self.samples.setdefault(sample.name, []).append(sample.mem_bytes)

    def summarise(self) -> dict[str, dict[str, float]]:
        out = {}
        for name, values in sorted(self.samples.items()):
            if not values:
                continue
            ordered = sorted(values)
            out[name] = {
                "samples": len(values),
                "p50_mib": round(statistics.median(ordered) / 1024**2, 1),
                "p95_mib": round(ordered[max(0, int(len(ordered) * 0.95) - 1)] / 1024**2, 1),
                "max_mib": round(ordered[-1] / 1024**2, 1),
            }
        return out


_MEM = re.compile(r"([\d.]+)\s*([KMGT]?i?B)", re.I)
_UNITS = {"b": 1, "kib": 1024, "mib": 1024**2, "gib": 1024**3, "kb": 1e3, "mb": 1e6, "gb": 1e9}


def _bytes(text: str) -> float:
    m = _MEM.match(text.strip())
    if not m:
        return 0.0
    return float(m.group(1)) * _UNITS.get(m.group(2).lower(), 1)


def project_containers() -> set[str]:
    """Names belonging to the `tamtree` Compose project only.

    A name prefix is not good enough: `docker-compose.dev.yml` runs as the
    separate `tamtree-dev` project, and a developer very often has it up at the
    same time. Sampling by prefix silently folds those containers into the
    memory table and makes the shape look far heavier than it is."""
    raw = sh(
        [
            "docker",
            "ps",
            "--filter",
            "label=com.docker.compose.project=tamtree",
            "--format",
            "{{.Names}}",
        ],
        quiet=True,
    )
    return {line.strip() for line in raw.splitlines() if line.strip()}


def foreign_containers() -> list[str]:
    """Other running containers — recorded as contention, never stopped. They
    are somebody's dev environment, and a sizing harness has no business
    terminating them; the honest move is to say what else was on the box."""
    raw = sh(
        ["docker", "ps", "--format", '{{.Names}}|{{.Label "com.docker.compose.project"}}'],
        quiet=True,
    )
    out = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        name, _, project = line.partition("|")
        if project.strip() != "tamtree":
            out.append(name.strip())
    return sorted(out)


def sample_containers(members: set[str] | None = None) -> list[ContainerSample]:
    raw = sh(
        ["docker", "stats", "--no-stream", "--format", "{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}"],
        quiet=True,
    )
    out = []
    for line in raw.strip().splitlines():
        if not line or "|" not in line:
            continue
        name, cpu, mem = line.split("|", 2)
        name = name.strip()
        if members is not None and name not in members:
            continue
        out.append(
            ContainerSample(
                name=name,
                cpu_pct=float(cpu.strip().rstrip("%") or 0),
                mem_bytes=_bytes(mem.split("/")[0]),
            )
        )
    return out


def wait_healthy(timeout_s: float = 300.0) -> float:
    """Seconds from now until the API answers /healthz with a 200. The caller
    times from `compose up`, so this returns the cold-start number."""
    import httpx

    start = time.time()
    deadline = start + timeout_s
    while time.time() < deadline:
        try:
            r = httpx.get(f"{HOST}/healthz", timeout=3.0)
            if r.status_code == 200:
                return round(time.time() - start, 1)
        except Exception:
            pass
        time.sleep(0.5)
    raise TimeoutError(f"/healthz never returned 200 within {timeout_s}s")


# --------------------------------------------------------------------- probes


def psql(db: str, query: str) -> str:
    return sh(
        [
            *compose("all-in-one"),
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "tamtree",
            "-d",
            db,
            "-tAc",
            query,
        ],
        cwd=COMPOSE_DIR,
        quiet=True,
        check=False,
    ).strip()


def db_snapshot() -> dict:
    """Everything that grows. `run_events` is broken out from the app database
    because it is the fastest-growing table in the schema and the only one with
    an operator-facing retention lever."""
    snap: dict[str, object] = {}
    for label, db in (("app_db_bytes", "tamtree"), ("temporal_db_bytes", "temporal")):
        raw = psql("tamtree", f"SELECT pg_database_size('{db}')")
        snap[label] = int(raw) if raw.isdigit() else None
    for label, query in (
        ("runs", "SELECT count(*) FROM runs"),
        ("run_steps", "SELECT count(*) FROM run_steps"),
        ("run_events", "SELECT count(*) FROM run_events"),
        (
            "run_events_bytes",
            "SELECT COALESCE(sum(pg_total_relation_size(c.oid)),0) FROM pg_class c "
            "JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.relname LIKE 'run_events%' "
            "AND n.nspname='public'",
        ),
    ):
        raw = psql("tamtree", query)
        snap[label] = int(raw) if raw.isdigit() else None
    return snap


def object_store_bytes(shape: str) -> int | None:
    """Bytes under the shared objects volume. The path is the same in both
    shapes; only which container mounts it differs."""
    service = "tamtree" if shape == "all-in-one" else "api"
    raw = sh(
        [*compose(shape), "exec", "-T", service, "du", "-sb", "/data/objects"],
        cwd=COMPOSE_DIR,
        check=False,
        quiet=True,
    ).strip()
    head = raw.split()[0] if raw else ""
    return int(head) if head.isdigit() else None


# ------------------------------------------------------------------ the phases


def run_locust(
    users: int, out_path: Path, members: set[str], duration: str = STEP_DURATION
) -> dict:
    env = dict(os.environ)
    env["TAMTREE_LOAD_SIZING_OUT"] = str(out_path)
    # The gate's own budget must not fail a deliberate overload step: the knee
    # search is *looking* for the breach. The budget is still recorded.
    env.setdefault("TAMTREE_LOAD_P95_MS", "100000")
    spawn = max(1, users // 5)
    cmd = [
        "uv",
        "run",
        "--with",
        "locust",
        "--with",
        "httpx",
        "locust",
        "-f",
        str(REPO / "deploy" / "load" / "locustfile.py"),
        "--host",
        HOST,
        "--headless",
        "-u",
        str(users),
        "-r",
        str(spawn),
        "-t",
        duration,
    ]
    print(f"  $ locust -u {users} -r {spawn} -t {duration}", flush=True)
    # Locust prints a stats block every few seconds for the whole run. Nothing
    # reads that stream while we are sampling containers, so it goes to a file
    # rather than a pipe — a full pipe buffer would deadlock the step.
    log_path = out_path.with_suffix(".log")
    with open(log_path, "w") as log:
        proc = subprocess.Popen(
            cmd, cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT, text=True
        )
        stats = Stats()
        while proc.poll() is None:
            for sample in sample_containers(members):
                stats.add(sample)
            time.sleep(3)

    tail = log_path.read_text()[-1500:]
    if "LOAD FAIL" in tail or "Traceback" in tail:
        print(tail)
    log_path.unlink(missing_ok=True)

    dataset = json.loads(out_path.read_text()) if out_path.exists() else {}
    dataset["container_memory"] = stats.summarise()
    return dataset


def measure(shape: str, *, skip_cold: bool = False) -> dict:
    RESULTS.mkdir(exist_ok=True)
    result: dict[str, object] = {
        "shape": shape,
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "reference_machine": reference_machine(),
        "host": HOST,
    }

    # 1. Cold start, from nothing. This is the D-DI9 input, so it is measured
    #    on the stock image with an empty plugin set — note that a build-time
    #    plugin stage makes it operator-variable.
    if not skip_cold:
        print("[1/5] cold start")
        sh([*compose(shape), "down", "-v"], cwd=COMPOSE_DIR, check=False)
        # Timed from before `up` — image pull/create and the two init jobs are
        # part of what an operator waits through, not overhead to discount.
        t0 = time.time()
        sh([*compose(shape), "up", "-d"], cwd=COMPOSE_DIR)
        wait_healthy()
        result["cold_start_s"] = round(time.time() - t0, 1)
        result["cold_start_note"] = (
            "stock image, empty plugin set; the build-time third-party-plugin stage "
            "makes this operator-variable"
        )
        print(f"      /healthz 200 after {result['cold_start_s']}s")
    else:
        sh([*compose(shape), "up", "-d"], cwd=COMPOSE_DIR)
        wait_healthy()

    # Sample only this project's containers, and record anything else sharing
    # the machine. A co-tenant dev stack does not invalidate the numbers, but it
    # does make them pessimistic, and a reader has to be told which it is.
    members = project_containers()
    result["project_containers"] = sorted(members)
    others = foreign_containers()
    if others:
        result["contention"] = {
            "other_running_containers": others,
            "note": (
                "these shared the Docker VM's CPU and memory during the run and were "
                "deliberately left running; treat the numbers as a floor on capacity"
            ),
        }
        print(f"      note: {len(others)} foreign container(s) sharing the box")

    # Checkpoint after every phase. A run that is interrupted — a stopped load
    # step, a laptop that has had enough — must not throw away the phases that
    # already completed; cold start and idle memory are expensive to re-measure
    # and were valid the moment they were taken.
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    partial_path = RESULTS / f"sizing-{shape}-{stamp}.json"

    def checkpoint() -> None:
        partial_path.write_text(json.dumps(result, indent=2))

    checkpoint()

    # 2. Idle resident memory, after the stack settles.
    print(f"[2/5] idle memory (settling {SETTLE_S}s)")
    time.sleep(SETTLE_S)
    idle = Stats()
    for _ in range(5):
        for sample in sample_containers(members):
            idle.add(sample)
        time.sleep(2)
    result["idle_memory"] = idle.summarise()
    checkpoint()

    # 3. Baseline growth counters, before any load.
    before = db_snapshot()
    before["object_store_bytes"] = object_store_bytes(shape)
    result["before"] = before

    # 4. The knee search: step users until p95 breaches the budget.
    print("[3/5] load steps")
    budget = float(os.environ.get("TAMTREE_LOAD_P95_MS_BUDGET", "1500"))
    steps = []
    knee = None
    for users in KNEE_STEPS:
        out = RESULTS / f"_step-{shape}-{users}.json"
        data = run_locust(users, out, members)
        total = data.get("total", {})
        p95 = total.get("p95_ms")
        steps.append(
            {
                "users": users,
                "p95_ms": p95,
                "p50_ms": total.get("p50_ms"),
                "rps": total.get("rps"),
                "requests": total.get("requests"),
                "failures": total.get("failures"),
                "memory": data.get("container_memory"),
            }
        )
        print(f"      {users} users → p95 {p95}ms, {total.get('rps')} rps")
        out.unlink(missing_ok=True)
        result["load_steps"] = steps
        checkpoint()
        if knee is None and p95 is not None and p95 > budget:
            knee = users
            print(f"      knee at {users} users (budget {budget:.0f}ms)")
            break
    result["load_steps"] = steps
    result["p95_budget_ms"] = budget
    result["knee_users"] = knee
    # A knee of None means the search ran out of steps, not that the shape has
    # no limit. Say which, so a reader never mistakes an unfinished search for a
    # measured "no knee".
    result["knee_found"] = knee is not None
    if knee is None and steps:
        result["knee_note"] = (
            f"p95 never exceeded {budget:.0f}ms up to {steps[-1]['users']} users; "
            "the breach point is above the range searched"
        )
    checkpoint()

    # 5. Growth per run, measured across everything the load just did.
    print("[4/5] growth")
    time.sleep(SETTLE_S)  # let the trace sink flush (32 rows / 2s) and workers drain
    after = db_snapshot()
    after["object_store_bytes"] = object_store_bytes(shape)
    result["after"] = after

    runs_delta = (after.get("runs") or 0) - (before.get("runs") or 0)
    result["runs_executed"] = runs_delta
    if runs_delta > 0:
        per_1k = {}
        for key in ("app_db_bytes", "temporal_db_bytes", "run_events_bytes", "object_store_bytes"):
            a, b = after.get(key), before.get(key)
            if a is not None and b is not None:
                per_1k[key] = round((a - b) / runs_delta * 1000)
        for key in ("run_steps", "run_events"):
            a, b = after.get(key), before.get(key)
            if a is not None and b is not None:
                per_1k[f"{key}_rows"] = round((a - b) / runs_delta * 1000)
        result["per_1000_runs"] = per_1k

    # 6. Throughput per vCPU — the number that maps a workload onto an instance.
    print("[5/5] throughput")
    vcpus = result["reference_machine"].get("docker_vm_cpus")  # type: ignore[union-attr]
    best = max((s for s in steps if not s["failures"]), key=lambda s: s["rps"] or 0, default=None)
    if best and vcpus:
        result["peak"] = {
            "users": best["users"],
            "rps": best["rps"],
            "runs_per_min_per_vcpu": round((best["rps"] or 0) * 60 / vcpus, 1),
            "note": "webhook accepts per second; a run is one accept plus its async execution",
        }

    result["complete"] = True
    checkpoint()
    print(f"\nwrote {partial_path.relative_to(REPO)}")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="P1.2 sizing measurement harness")
    ap.add_argument("--shape", choices=["all-in-one", "scale"], default="all-in-one")
    ap.add_argument("--skip-cold", action="store_true", help="reuse a running stack")
    ap.add_argument("--keep-up", action="store_true", help="leave the stack running afterwards")
    args = ap.parse_args()

    if not shutil.which("docker"):
        print("docker not found", file=sys.stderr)
        return 2
    try:
        measure(args.shape, skip_cold=args.skip_cold)
    finally:
        if not args.keep_up:
            sh([*compose(args.shape), "down", "-v"], cwd=COMPOSE_DIR, check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
