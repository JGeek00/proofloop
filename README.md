# Proofloop

Proofloop is a provider-independent development workflow: an orchestrator
skill plus nine role skills, backed by a deterministic local runner
(`proofloop`). It aims for the speed of an ad-hoc agent session with the
guarantee that a task only closes when every acceptance criterion has
evidence on the current delivery.

It works from a normal prompt in your orchestrator (T3 Code with Codex,
Claude, Pi, OpenCode or similar): give it the task, details and images if
needed, and it advances on its own. It only stops when the result is
`VERIFIED` or when it needs a clarification, data or access from you.

## How it works

Every task is classified at triage time. The runner recomputes the route,
so the classification cannot be talked away.

| | Quick route | Full route |
|---|---|---|
| When | Understood, local, single-area, low-risk (all four facts true) | Anything else, or any doubt |
| Specification | Compact frozen base | Full technical base with findings (F#), design (D#) and criteria (S#) |
| Research | Focused, by the orchestrator | Parallel `proofloop-research` agents |
| TDD | Yes: RED before GREEN | Yes: RED before GREEN |
| Deterministic checks | Yes (`proofloop check`) | Yes |
| Independent acceptance | Orchestrator (not the author) | Independent agent (`proofloop-acceptance`) |
| Independent review | — | Another agent (`proofloop-review`) |
| UI/emulator validation | When applicable | When applicable |

Anyone can escalate quick → full at any point (`proofloop escalate`); the
route never downgrades. Corrections never edit the frozen specification:
each round is appended as `A001.md`, `A002.md`, … with its findings,
hypothesis, sources, changes and repeat results, pinned by SHA-256. Later
evidence invalidates earlier verdicts, and closure requires checks plus
candidate-bound acceptance (and, on full, a distinct review).

## Skills

| Skill | Role |
|---|---|
| `proofloop` | Orchestrator: entry, delegation, routes, corrections, closure |
| `proofloop-triage` | Scope, complexity facts, quick/full classification |
| `proofloop-research` | Code, documentation and primary-source research (F#) |
| `proofloop-spec` | Implementable technical specification and plan JSON |
| `proofloop-test` | Observable test plan, exact commands, RED reproduction |
| `proofloop-implement` | Minimal TDD implementation on the frozen base |
| `proofloop-acceptance` | Requirement-by-requirement validation from outside the code |
| `proofloop-review` | Independent review of the integrated candidate |
| `proofloop-ui` | Browser, simulator and emulator verification with artifacts |
| `proofloop-fix` | One correction round; returns the appendix data |

The runner contract and a worked example (Android search keeping spaces,
with two correction appendices) live in
`skills/proofloop/references/protocol.md` and `references/example.md`.

## Install

Requires Python 3.9+ (standard library only) and git in PATH for
fingerprinting git checkouts.

```sh
python3 install.py
```

This stages a versioned copy under `~/.local/share/proofloop/`, symlinks
the ten skills into `~/.agents/skills/` and `~/.claude/skills/`, links
`~/.local/bin/proofloop`, and adds one marked activation rule to each
provider file (`.codex/AGENTS.md`, `.pi/agent/AGENTS.md`,
`.claude/CLAUDE.md`, `.config/opencode/AGENTS.md`) when present or to be
created. Running it again is safe: it upgrades in place and refuses to
overwrite occupied paths or modified rule blocks.

### Upgrade / migration from the legacy Spanish workflow

Upgrading is just running `install.py` again on the new checkout. The
installer recognizes the legacy `desarrollo-verificado` activation block
and retires it, so exactly one delegation rule stays active. Existing task
state is preserved: the runner still reads
`~/.local/state/desarrollo-verificado/runs/` and the legacy `DV_HOME`, and
interprets the old `corta`/`completa` route labels as `quick`/`full`, so an
in-flight task keeps its pinned history and its review requirement.
Specifications in `docs/specs/<id>/` per project are untouched.

### Remove

```sh
python3 install.py --remove
```

Removes the activation rules (both Proofloop and any recognized legacy
block) and the symlinks. Specifications, task state and evidence logs are
kept.

## Use

Ask for an implementation, fix, port or refactor in a project thread; the
activation rule starts Proofloop automatically. To drive the runner
directly (JSON object on stdin, JSON result on stdout):

```sh
echo '{"understood":true,"local":true,"single_area":true,"low_risk":true}' | proofloop classify
proofloop start <task-id> < plan.json   # freezes spec.md under docs/specs/<task-id>/
proofloop red <task-id>                 # expected failures (RED)
proofloop check <task-id>               # mandatory checks on the integrated tree
proofloop status <task-id>              # route, candidate, next, blockers, logs
proofloop show <task-id>                # frozen base + appendices, in order
proofloop accept <task-id> < report.json
proofloop review <task-id> < report.json   # full route only, distinct author
proofloop close <task-id>               # VERIFIED only when nothing is pending
```

Task state (fingerprints, verdicts, logs) lives outside the repository in
`~/.local/state/proofloop/runs/` (override with `PROOFLOOP_HOME`). Checks
are argument lists, never shell strings; `test` checks can also verify a
JUnit XML report or an XCResult bundle produced by the same run. See
`skills/proofloop/references/protocol.md` for the full plan/report schema.

## Test

```sh
python3 -B -m unittest discover -s tests -v
```

## Repository layout

```text
install.py                 Installer / upgrader / remover
skills/proofloop/          Orchestrator skill, references and runner scripts
skills/proofloop-*/        One skill per role
tests/                     Behaviour tests for runner, history, reports, installer
```

Runtime state, generated specifications of *other* projects, caches and
local archives are never part of this repository.
