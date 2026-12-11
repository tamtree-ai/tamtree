"""Build the Compose bundle a release attaches as `tamtree-docker.tar.gz`.

    python scripts/release_bundle.py --version 0.1.0 --image ghcr.io/tamtree-ai/tamtree [--out dist]

The bundle lets someone run a release without the source code. It unpacks to
the same paths as a clone, `tamtree/deploy/docker` and `tamtree/deploy/monitoring`,
so the docs give one set of commands for both. Inside it, the Compose files run
the published image `<image>:<version>` and have no `build:` block: there is no
source tree to build from. `TAMTREE_IMAGE` still overrides the image.

Only tracked files go in (`git ls-files`), so a maintainer's local `.env` or
generated secrets never ship. The dev overlay, the app Dockerfile and the
plugin list the Dockerfile installs (third-party-plugins.txt) stay out: they
only matter when building from the source tree.
"""

from __future__ import annotations

import argparse
import io
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE_NAME = "tamtree-docker.tar.gz"
INCLUDE = ("deploy/docker/", "deploy/monitoring/")
EXCLUDE = {
    "deploy/docker/.gitkeep",
    "deploy/docker/Dockerfile",
    "deploy/docker/docker-compose.dev.yml",
    "deploy/docker/third-party-plugins.txt",
}

# The app's build anchor, as it appears in the base file and the scale overlay.
BUILD_BLOCK = """x-app-build: &app-build
  build:
    context: ../..
    dockerfile: deploy/docker/Dockerfile
  image: ${TAMTREE_IMAGE:-tamtree:local}
"""
REWRITE = {
    "deploy/docker/docker-compose.yml": BUILD_BLOCK,
    "deploy/docker/docker-compose.scale.yml": BUILD_BLOCK,
}
ENV_EXAMPLE = "deploy/docker/.env.example"
ENV_IMAGE_LINE = "#TAMTREE_IMAGE=tamtree:local\n"


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "--", *INCLUDE, "LICENSE"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    return sorted(f for f in out if f not in EXCLUDE)


def rewrite(path: str, text: str, image_ref: str) -> str:
    if path in REWRITE:
        block = REWRITE[path]
        if text.count(block) != 1:
            raise SystemExit(f"{path}: the app build anchor changed; update BUILD_BLOCK")
        pinned = f"x-app-build: &app-build\n  image: ${{TAMTREE_IMAGE:-{image_ref}}}\n"
        return text.replace(block, pinned)
    if path == ENV_EXAMPLE:
        if text.count(ENV_IMAGE_LINE) != 1:
            raise SystemExit(f"{path}: the TAMTREE_IMAGE line changed; update ENV_IMAGE_LINE")
        return text.replace(ENV_IMAGE_LINE, f"#TAMTREE_IMAGE={image_ref}\n")
    return text


def build(version: str, image: str, out: Path) -> Path:
    image_ref = f"{image.lower()}:{version}"
    out.mkdir(parents=True, exist_ok=True)
    dest = out / BUNDLE_NAME
    with tarfile.open(dest, "w:gz") as tar:
        for rel in tracked_files():
            src = ROOT / rel
            data = src.read_bytes()
            if rel in REWRITE or rel == ENV_EXAMPLE:
                data = rewrite(rel, data.decode(), image_ref).encode()
            info = tarfile.TarInfo(f"tamtree/{rel}")
            info.size = len(data)
            info.mode = 0o755 if src.stat().st_mode & 0o111 else 0o644
            info.mtime = 0
            tar.addfile(info, io.BytesIO(data))
    return dest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--version", required=True, help="release version, e.g. 0.1.0")
    ap.add_argument(
        "--image", required=True, help="image repository, e.g. ghcr.io/tamtree-ai/tamtree"
    )
    ap.add_argument("--out", default="dist", type=Path)
    args = ap.parse_args()
    dest = build(args.version, args.image, args.out)
    print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
