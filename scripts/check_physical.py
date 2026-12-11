"""Reject missing or failing physical metrics, including fanout and every corner."""
import json
import math
import sys
from pathlib import Path

CORNERS = tuple(f"{rc}_{pvt}" for rc in ("nom", "min", "max")
                for pvt in ("tt_025C_3v30", "ss_125C_3v00", "ff_n40C_3v60"))

ZERO_METRICS = (
    "design__max_slew_violation__count",
    "design__max_cap_violation__count",
    "design__max_fanout_violation__count",
    "timing__setup_vio__count",
    "timing__hold_vio__count",
    "route__drc_errors",
    "magic__drc_error__count",
    "design__lvs_error__count",
    "antenna__violating__nets",
)


def check(metrics):
    errors = []
    for key in ZERO_METRICS[:5]:
        for corner in CORNERS:
            name = f"{key}__corner:{corner}"
            if name not in metrics:
                errors.append(f"missing metric: {name}")
    for key in ZERO_METRICS:
        if key not in metrics:
            errors.append(f"missing metric: {key}")
            continue
        matches = {k: v for k, v in metrics.items()
                   if k == key or k.startswith(key + "__corner:")}
        for name, value in matches.items():
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value != 0:
                errors.append(f"{name} = {value}; expected zero")
    for key in ("timing__setup__ws", "timing__hold__ws"):
        value = metrics.get(key)
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            errors.append(f"{key} = {value}; expected nonnegative slack")
    # Fixed 1x1 GF180 template die: 346.64 x 160.72 um (55712 um^2 rounded).
    area = metrics.get("design__die__area")
    if not isinstance(area, (int, float)) or abs(area - 55712) > 1:
        errors.append(f"unexpected 1x1 die area: {area}")
    return errors


if __name__ == "__main__":
    metrics = json.loads(Path(sys.argv[1]).read_text())
    failures = check(metrics)
    if failures:
        print("Physical signoff FAILED:\n" + "\n".join(failures))
        sys.exit(1)
    print("Physical signoff passed: zero electrical/physical violations; setup and hold pass in 1x1.")
