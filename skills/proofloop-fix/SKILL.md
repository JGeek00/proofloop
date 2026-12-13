---
name: proofloop-fix
description: Resolves a round of discrepancies against the current criteria and delivers the appendix data. Acts only in the role assigned by proofloop.
---

# Discrepancy correction

Receive the affected S#, the finding and the version. Read `~/.local/bin/proofloop show ID`, reproduce the discrepancy and consult the latest report per criterion. Distinguish an implementation defect from a regression, an environment error or an ambiguity. Delegate nothing.

If needed, prepare a regression test before fixing. Tell the orchestrator about additional checks. Never delete cases, relax assertions or change criteria to get an approval. If the change affects a design decision, explain with sources why and preserve scope. A product contradiction goes back to the parent. Repair only the assigned areas and repeat the affected checks. If the same defect persists, offer a different evidence-backed hypothesis.

Return to the orchestrator the IDs, origin, reviewed version, steps, expected, observed, diagnosis and sources, the change made, checks and results, pending risks and a reference to the previous round. Never edit the base or the appendices. The orchestrator records the round even when unresolved.
