---
name: proofloop-acceptance
description: Validates the requested behavior from outside the code, requirement by requirement, on the integrated version. Acts only in the role assigned by proofloop.
---

# Independent acceptance

First read the literal request and attachments and derive scenarios without consulting the author's explanation. Then review `~/.local/bin/proofloop show ID`. Contrast every expectation with the base and appendices. Verify the `candidate` identifier at the start and end via `proofloop status ID`. Never edit, delegate or close.

- Reproduce the user case from the product's real entry point. Observe prior state, action, result and nearby regression. Static inspection does not certify an interaction.
- API or CLI: contrast response, output, errors, exit code and persistent effects in a safe environment, including limits and serialization. Performance: use the same data, device and scenario before and after, with the agreed metric.
- Web or mobile UI: follow `proofloop-ui` to check the running delivery. Never confuse a ViewModel test with a typing, navigation or rendering test.
- Reuse current technical checks. Add at least one independent check derived from the original. If there is no equivalent way to verify an S#, state what is missing.

Deliver the `accept` JSON defined in [the runner protocol](../proofloop/references/protocol.md) only if everything passes. If something fails, deliver `by`, `ids` and a `reason` with steps, expected, observed, version and references for `reject`. Never deliver a partial approval.
