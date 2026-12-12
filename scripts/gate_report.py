"""Publish unittest outcomes only when the workflow requests a report."""
import json
import os
import unittest


class GateResult(unittest.TextTestResult):
    def record(self, test, status):
        report = self.report
        if report:
            with open(report, "a", encoding="utf-8") as stream:
                print(json.dumps({"test": test.id().rsplit(".", 1)[-1],
                                  "environment": "python", "status": status}), file=stream)

    def addSuccess(self, test):
        super().addSuccess(test)
        self.record(test, "passed")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.record(test, "skipped")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.record(test, "failed")

    def addError(self, test, err):
        super().addError(test, err)
        self.record(test, "failed")


def main():
    report = os.environ.pop("PROJECT_WORKFLOW_GATE_REPORT", None)
    if report:
        # Child test fixtures run their own gates. Keep their cases out of this suite's report.
        GateResult.report = report
        unittest.main(testRunner=unittest.TextTestRunner(resultclass=GateResult))
    else:
        unittest.main()
