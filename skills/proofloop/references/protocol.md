# Runner contract

`proofloop` is `~/.local/bin/proofloop`. From the project root, pick a unique, descriptive lowercase ID without spaces. Use the same ID and root when resuming. In monorepos, work from the common root and name each module in its commands. Keep drafts and screenshots outside the code, in a private task directory. Commands with input receive **one JSON object on stdin**. Never include secrets or personal data in plans or logs.

## Classification and plan

`proofloop classify` receives only the `facts` object. The quick route requires four true values. When in doubt, mark the affected factor false. `proofloop start ID < plan.json` recomputes the route, generates the specification and pins its fingerprint. Adapt this example to what you really observed.

```json
{
  "request": "Keep the trailing space while typing in the search box",
  "facts": {"understood": true, "local": true, "single_area": true, "low_risk": true},
  "author": "search-dev",
  "findings": "F1 · search.js, edit(): trim() removes the intermediate space while typing. The repository already normalizes the request.",
  "design": "D1 · S1/F1 · Keep the original text in edit and normalize on query. Keep the empty-query behavior.",
  "criteria": {"S1": "Typing a then a space keeps \"a \". Test both states and the query."},
  "checks": [
    {"name":"focus","kind":"test","covers":["S1"],"cmd":["node","--test","--test-reporter=spec","search.test.js"],"red":"expected a trailing space","passed":"✔ keeps the space"},
    {"name":"suite","kind":"test","cmd":["node","--test","--test-reporter=spec"],"passed":"pass [1-9][0-9]*"}
  ]
}
```

- `request` records the relevant assignment literally and references attachments. `findings` and `design` accept multiline Markdown, with findings, sources and decisions. `author` identifies the real implementer or team, never the verifier. `criteria` holds S1, S2… with verifiable actions and outcomes. Include every mandatory CI check reproducible in the environment. On the quick route a single check may be both test and suite.
- `cmd` is an argument list, with no implicit shell. The runner launches only those commands, from the root. Review scope and safety before pinning them. `kind` accepts `test`, `build`, `lint` and `check`. Optional `timeout` is in seconds, default 1200. `passed` is a multiline Python regular expression over combined output. Demand an unambiguous signal: real names or a positive count. If the runner only shows generic success, use a project adapter that reads its real report and errors on zero cases, skips or failures. Never fabricate success markers.
- `red` is the pattern of the concrete failure before the fix, distinct from `passed`. A test check with RED must state `covers`. For each criterion without RED add `"exception":{"S2":"specific reason and alternative"}`. Reserve this for already-correct behavior, changes not testable with RED or real technical exceptions. Cover each criterion with `covers` or `ui`. Mandatory checks remain required.
- For UI add `"ui":["S1"]` with every visual or interaction criterion. They also require runtime artifacts. [Detailed Android example](example.md).
- `proofloop show ID` returns the base and appendices in order. `proofloop status ID` reports route, candidate, next check, blockers and log locations. Never store the plan in the project as a mutable source.

## Execution

1. The agent writes the tests. `proofloop red ID` runs all RED checks, or `proofloop red ID focus` only that one. It accepts only a non-zero exit and the expected failure. Read the log and confirm it comes from the behavior. If the failure is something else, fix that before implementing. Do not repeat an admitted RED.
2. Implement and run `proofloop check ID focus` for a focused test. After integrating, run `proofloop check ID` for every required check. The script validates exit code, signal and content fingerprint. A failed suite opens an issue. If the process changes source files, identify the cause and repeat on a stable tree. A later change invalidates acceptance.
3. Get `candidate` with `proofloop status ID` **before** reviewing. Pass that exact value to the verifiers. Record the real report with `proofloop accept ID` and, on the full route, `proofloop review ID`. Format of both:

```json
{"candidate":"status-fingerprint","by":"real-verifier","evidence":{"S1":"Action, observed result and test locator"},"artifacts":{"S1":"/absolute/path/trace-or-screenshot"}}
```

   `artifacts` may be omitted for criteria without UI. Each report covers exactly the current S# set. The reviewer may reuse the verifier's screenshot after inspecting it. Paths must stay accessible and unchanged. Use the agents' real identifiers. On the full route, review and acceptance must come from agents different from each other and from the author.
4. `proofloop close ID` emits `VERIFIED` only after passing the checks. A non-zero exit requires resolving the reason. The program checks structure, outputs and integrity. Agents must judge test relevance and visual evidence.

## Changes and rounds

- `proofloop reject ID` receives `{"by":"qa","ids":["S1"],"reason":"Steps, expected and observed"}`. It keeps the task open. A failed integrated suite already creates an issue, visible in `status`.
- After each round, `proofloop append ID` receives `{"ids":["S1"],"summary":"Origin, hypothesis, sources, revision, changes, repeat results and pending items"}`. It covers every issue ID of the round. If it still fails, record the finding again. The write creates the next A###.md. The base is preserved. Acceptance reports on earlier history expire.
- `proofloop escalate ID` receives `{"reason":"concrete new risk"}` to move to full without restarting.
- `proofloop change ID` adds the user's quote and the full current plan via `{"source":"literal text and origin of the change","plan":{...}}`. Only for explicit product changes. `proofloop amend ID` uses the same shape for a justified technical amendment keeping requirements and checks. Review and documentarily close open issues first. Add new tests for new requirements. Valid REDs of unchanged rules are kept.
- The specification lives in `docs/specs/ID/`. State, fingerprints and logs live in `~/.local/state/proofloop/runs/` outside the repository. `PROOFLOOP_HOME` may change that root for isolated environments (the legacy `DV_HOME` and `~/.local/state/desarrollo-verificado` are still read, so pre-rename tasks keep working). Never edit that state. If an integrity check fails, restore the original bytes from a trusted copy or ask for the missing data.

## Test reports

On Android and Xcode use `report` whenever structured reports exist. Each declared check also verifies output and exit code. Get the real test names, target and project module. These snippets are examples of fields for a `test` check.

**JUnit XML and Gradle.** Use project-relative paths and exact cases (name or class and method). Force execution when Gradle could reuse previous results. The reader only accepts documents generated during the current command.

```json
{"cmd":["./gradlew",":app:testDebugUnitTest","--tests","*SearchTest","--rerun-tasks"],"report":{"format":"junit","path":"app/build/test-results/testDebugUnitTest/TEST-*.xml","cases":["com.example.SearchTest.preserveSpace"]},"passed":"BUILD SUCCESSFUL"}
```

**XCTest and Swift Testing.** Use a fresh bundle per run. The runner replaces `{run}` with a unique path outside the repository. Get the identifier from `xcrun xcresulttool get test-results tests`.

```json
{"cmd":["xcodebuild","test","-scheme","App","-destination","platform=iOS Simulator,name=iPhone 17","-resultBundlePath","{run}.xcresult"],"report":{"format":"xcresult","path":"{run}.xcresult","cases":["SearchTests/testSpace()"]},"passed":"TEST SUCCEEDED"}
```

Complete each check with name, kind, criteria and failure pattern tied to the assertion. The reader rejects missing, empty, skipped, unexpected or stale results. A UI check additionally requires the functional `proofloop-ui` test. Never change project configuration to suit these examples.
