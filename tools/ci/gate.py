"""Evaluate the results of this workflow run, including skips and cancellation."""

import json
import os

REQUIRED = {"python-check", "r-check", "architecture", "exchange"}


def accepted(needs):
    return set(needs) == REQUIRED and all(
        needs[job].get("result") == "success" for job in REQUIRED
    )


if __name__ == "__main__":
    states = json.loads(os.environ["QM_NEEDS"])
    print({job: details["result"] for job, details in states.items()})
    raise SystemExit(0 if accepted(states) else 1)
