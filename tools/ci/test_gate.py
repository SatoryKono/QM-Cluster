import unittest
from gate import accepted, REQUIRED


class Gate(unittest.TestCase):
    def test_full_current_run(self):
        states = {job: {"result": "success"} for job in REQUIRED}
        self.assertTrue(accepted(states))
        for key in REQUIRED:
            for result in ("failure", "skipped", "cancelled"):
                self.assertFalse(accepted({**states, key: {"result": result}}))
            self.assertFalse(
                accepted({job: v for job, v in states.items() if job != key})
            )

    def test_w38_ruleset_rejects_failed_check(self):
        self.fail("Intentional failure for W38 ruleset acceptance (#44)")
