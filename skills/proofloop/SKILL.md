---
name: proofloop
description: End-to-end orchestrator for software development tasks. Implements features, fixes, ports and refactors with subagents, TDD, a technical specification and mandatory checks. Activates on product-change requests, also without a command. Excludes queries, planning without implementation and delegated assignments.
---

# Proofloop

If you received a delegated assignment, follow only the assigned role. The orchestrator is solely responsible for the history and for closing. Respect the user's instructions, project rules and session authorizations. Never assume permission to publish, merge, deploy or include someone else's work.

## Entry and coordination

1. Read the original message, images, examples and corrections. Distinguish design references from failure screenshots. Review project instructions, the initial diff, CI and available commands. Use `proofloop-triage` to determine complexity before implementing. On a continuation, recover the thread/task ID and run `proofloop status ID` and `proofloop show ID`. Do not open another specification for a correction.
2. Read [the runner contract](references/protocol.md). Use `~/.local/bin/proofloop` from the same root for the whole task. The other skills resolve in `~/.agents/skills/<name>/SKILL.md`. An agent drafting a plan must also read the contract.
3. Delegate automatically with the native tool for the same provider, or T3 delegation for another provider, isolation, or when native subagents are unavailable. Check available capabilities before delegating across providers. Do not pin models or enable disabled providers. If no tool exists, do the possible tasks yourself, report the limitation and never attribute an independent review to a fictional agent.
4. Head every assignment with `PROOFLOOP-ROLE <skill>`. Include its skill path, objective, root, original request or accessible reference, attachments, S# to cover, edit limits, authorized commands, shared files and expected tests. Include `proofloop show ID` output after the base is frozen. Do not assume attachments are inherited. Workers never delegate recursively. Gather results before advancing. Do not duplicate writes, builds or a device check.
5. Resolve technical decisions with evidence. If ambiguities with observable consequences remain, ask about them with a recommendation and continue with what is independent. Do not ask for approval between phases. Apply the chosen route automatically.

## Quick route

For a single, well-bounded, low-risk behavior. Triage yourself, draft a brief plan with `proofloop-spec`, and freeze the base. Delegate to a single agent the regression test, RED, minimal implementation and focused check, following `proofloop-test` and `proofloop-implement`. That agent may run RED and the named checks, never close. As orchestrator, independent of the author, run or verify the integrated checks, perform acceptance and close. If complexity appears, escalate immediately with `proofloop escalate` and continue on the full route, keeping valid work.

## Full route

1. Delegate `proofloop-research` in parallel for independent areas, documentation or existing patterns. Gather sources, versions and contradictions. Resolve product questions before freezing affected decisions.
2. Commission `proofloop-spec` with a draft another agent can implement from scratch. `proofloop-test` defines cases, exact commands and evidence, and contrasts the draft with the original request. Review coverage in both directions, fix the draft, and run `proofloop start` before the first code or test change.
3. Delegate RED to `proofloop-test`. Then delegate to `proofloop-implement` by behavior and dependencies, in parallel only with disjoint surfaces. Integrate results and run `proofloop check` on the whole. One shared suite per version. Reuse current, complete logs.
4. With checks green, commission `proofloop-acceptance` and `proofloop-review` from agents independent of the author. They may work at the same time on the same candidate, read-only. Provide the original first to avoid bias. For UI, the acceptance owner also uses `proofloop-ui`. The orchestrator may play a verification role if it did not implement the change. Record their reports separately, with the exact candidate each observed.

## Corrections and termination

- If a check fails, diagnose the cause. If acceptance or review fails, use `proofloop reject`. Group findings by round, delegate `proofloop-fix` and repeat test and checks. Record every round in an appendix, even when it fails or stays blocked. Repeat the applicable acceptance and review on the new candidate. Never accept an old result.
- If the same failure repeats without progress, escalate the route and change hypothesis with an independent diagnosis. If after two different approaches no viable path remains, keep the state and ask for the concrete missing data, access or decision. On resume, check the logs. Do not keep retrying blindly.
- If the user changes the assignment, keep their text in `proofloop change`. Justified design changes use `proofloop amend`. The base and previous appendices are immutable.
- Only say "verified" when `proofloop close ID` returns `VERIFIED` and the observed evidence covers the full original request. Briefly report results, tests and the specification path. A finished turn, a successful build or a report without evidence does not prove the result. If an essential test is missing, report what remains and how to resume.

Role skills: `proofloop-triage`, `proofloop-research`, `proofloop-spec`, `proofloop-test`, `proofloop-implement`, `proofloop-acceptance`, `proofloop-review`, `proofloop-ui`, `proofloop-fix`.
