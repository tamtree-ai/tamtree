# Chart copy of the alert rules

Helm can only read files inside the chart directory, so the rules are mirrored
here from `deploy/monitoring/alerts/`, which stays the canonical copy.

Do not edit this copy. Change `deploy/monitoring/alerts/tamtree.rules.yml` and
run `make monitoring-sync`; CI fails if the two drift.
