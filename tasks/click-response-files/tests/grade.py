"""Run the repository test suite in-process and grade it SWE-bench style.

Used both by the Harbor verifier (``--reward``) and by the factory itself
(``--results``) to classify fail_to_pass / pass_to_pass tests.
"""

from __future__ import annotations

import argparse
import json
import sys


class _Collector:
    def __init__(self) -> None:
        self.outcomes: dict[str, str] = {}

    def pytest_runtest_logreport(self, report):  # noqa: ANN001
        prev = self.outcomes.get(report.nodeid)
        if report.when == "call":
            if prev != "failed":
                if hasattr(report, "wasxfail"):
                    self.outcomes[report.nodeid] = "xfail"
                else:
                    self.outcomes[report.nodeid] = report.outcome
        elif report.failed:
            self.outcomes[report.nodeid] = "failed"
        elif report.skipped and prev is None:
            self.outcomes[report.nodeid] = "skipped"


def run_suite(extra_args: list[str]) -> dict[str, str]:
    import pytest

    collector = _Collector()
    args = ["-q", "-p", "no:cacheprovider", "-p", "no:randomly", "tests", *extra_args]
    pytest.main(args, plugins=[collector])
    return collector.outcomes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--f2p")
    ap.add_argument("--p2p")
    ap.add_argument("--reward")
    ap.add_argument("--report")
    ap.add_argument("--results", help="write raw nodeid->outcome JSON and exit")
    ns, extra = ap.parse_known_args()

    outcomes = run_suite(extra)

    if ns.results:
        with open(ns.results, "w") as f:
            json.dump(outcomes, f, indent=0, sort_keys=True)
        return 0

    f2p = json.load(open(ns.f2p))
    p2p = json.load(open(ns.p2p))
    passed = {k for k, v in outcomes.items() if v == "passed"}
    f2p_pass = [t for t in f2p if t in passed]
    # A regression test fails if it fails, errors or disappears (e.g. its module
    # no longer imports). A test the host platform skips is not a failure.
    p2p_fail = [t for t in p2p if outcomes.get(t) not in ("passed", "skipped")]

    if p2p_fail:
        reward = 0.0
    elif not f2p:
        reward = 0.0
    else:
        reward = round(len(f2p_pass) / len(f2p), 4)

    with open(ns.reward, "w") as f:
        f.write(f"{reward}\n")

    report = {
        "reward": reward,
        "fail_to_pass": {"total": len(f2p), "passed": len(f2p_pass),
                         "failing": sorted(set(f2p) - set(f2p_pass))},
        "pass_to_pass": {"total": len(p2p), "failed": len(p2p_fail),
                         "failing": p2p_fail[:50]},
    }
    if ns.report:
        with open(ns.report, "w") as f:
            json.dump(report, f, indent=2)
    summary = {
        k: (v if k == "reward" else {kk: vv for kk, vv in v.items() if kk != "failing"})
        for k, v in report.items()
    }
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
