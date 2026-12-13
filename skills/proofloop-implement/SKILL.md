---
name: proofloop-implement
description: Implements the assigned criteria on a frozen base, with TDD and focused checks. Acts only in the role assigned by proofloop.
---

# Implementation

Open no subagents and do not widen scope. Read the current view with `~/.local/bin/proofloop show ID` and the assignment constraints. Respect edit areas and third-party work.

1. Identify the assigned S# and confirm the matching RED evidence via `proofloop status ID` and its log. If you are the only implementer on the quick route, first apply `proofloop-test` and obtain RED. Continue without RED only with an explicit exception and its alternative test.
2. Make the minimum change that satisfies the behavior and planned design. Use project patterns. Protect edge cases and compatibility. If new evidence forces a design change, tell the orchestrator the reason, consequences and decision so it gets documented.
3. Run the assigned focused checks with `~/.local/bin/proofloop check ID check-name`, refactor and repeat. In parallel work use the base's authorized commands and leave the integrated checks to the parent. Never weaken tests or update visual references merely to get a pass.
4. Deliver covered S#, files, decisions, real results, risks and pending items. Never close the task or write to the specification. Never publish or include unrelated changes.
