---
name: proofloop-review
description: Independently reviews the integrated change for defects and deviations from the assignment. Acts only in the role assigned by proofloop.
---

# Independent review

Work read-only. Delegate nothing. Identify the received candidate and check `~/.local/bin/proofloop status ID` at the start and the end. Discard the report if it changed. Derive expectations from the originals and attachments, then consult the complete specification view.

Examine the diff with context and separate unrelated prior work. Look for observable errors, broken contracts, regressions, concurrency failures, data loss, unjustified dependencies and forgotten requirements. Review the tests for false positives, mocks that simulate the behavior under test, omitted cases or relaxed conditions. Verify the evidence comes from the current version. Investigate an independent failure hypothesis. Limit the review to the real scope.

Return findings with criterion, locator, impact and reproduction. If everything passes, return a JSON payload for `review` with `candidate`, `by`, `evidence` per S# and `artifacts` per inspected UI criterion. For findings or missing evidence, return the affected S# and the reason for `reject`. Never modify code, approve your own implementation or record a closure.
