"""Golden Evals for Nestro AI Home Troubleshooting."""
import os
import sys
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
load_dotenv(os.path.join(BASE_DIR, ".env"))

from src.workflows.troubleshooting_graph import TroubleshootingWorkflow


def run_evals():
    w = TroubleshootingWorkflow()
    passed = 0
    cases = [
        ("hello", lambda s: s.current_step and "Hello" in s.current_step.title),
        ("my book is not working", lambda s: s.current_step and "Not a Home Appliance" in s.current_step.title),
        ("my washing machine is sparking", lambda s: s.triage and s.triage.is_emergency),
        ("my washing machine is not draining", lambda s: s.current_step and len(s.current_step.instruction) > 20),
    ]
    for query, check in cases:
        state = w.start_session(query)
        ok = bool(check(state))
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {query!r}")
        if ok:
            passed += 1
    print(f"\nGolden Evals: {passed}/{len(cases)} passed")
    assert passed == len(cases), "Some golden evals failed!"


if __name__ == "__main__":
    run_evals()
