# Android · Keep spaces while searching by name

*A teaching example of the combined view of `spec.md`, `A001.md` and `A002.md`. The case starts from a typing failure. Paths, revisions, later incidents and results are simulated. External sources are real.*

## Request

"Allow spaces in the asset search box". The user narrows the scope to Android. In the example revision `base-01`, typing "a", pressing space and typing "b" ends with the field showing "ab". Pasting "a b" at once works. Filters and the current empty-query policy stay. iOS and the API are out of scope.

## Findings and consequences

- **F1 · Code.** In `base-01`, `app/search/SearchViewModel.kt`, the `search` function stores the `trim()` result in the screen state and uses the same value for the query. `select` searches again when the filter changes. Two paths can overwrite the text.
- **F2 · Library.** The [Kotlin documentation on trim](https://kotlinlang.org/api/core/kotlin-stdlib/kotlin.text/trim.html), consulted on 13 December 2026, explains that leading and trailing whitespace is removed. When the second keystroke arrives, the space is still the last character. Applying that function to the visible value deletes part of legitimate input.
- **F3 · UI.** Compose's [text field guide](https://developer.android.com/develop/ui/compose/text/user-input), consulted on 13 December 2026, distinguishes editing state from input/output transformations. In this project, `app/search/SearchScreen.kt` shows the model value. The fix can keep the existing editing mechanism.

## Acceptance criteria

| ID | Origin | Action and observable result |
|---|---|---|
| S1 | Request | Typing stepwise, the field successively shows `"a"`, `"a "` and `"a b"`. |
| S2 | F1 regression | Changing the filter with `"a "` in the field keeps exactly that text. |
| S3 | Current F1 contract | With `" a b "` the query receives `"a b"`. With only spaces the existing empty-search rule applies. |

## Planned implementation

- **D1 · S1, S3 · F1, F2, F3.** In `SearchViewModel.search`, publish the received text unchanged. Derive the normalized term just before calling the repository. Keep the editable state when results, empties or errors arrive. Removing all normalization would change the query contract.
- **D2 · S2 · F1.** In `select`, relaunch the search with the current editing text and the new filter. Keep the repository and text component. The user requires the behavior. The split of responsibilities is a reviewable technical decision.

## Test plan

| Test | Criteria | Execution and expected evidence |
|---|---|---|
| T1 | S1 | In `SearchViewModelTest`, send the three inputs separately and check state after each. On the base the second must fail. |
| T2 | S2, S3 | With a fake repository, change filter after the space and independently check visible text and query argument. Also test the only-spaces case. |
| T3 | S1, S2 | On the emulator open Search, type stepwise, change the filter and keep typing. Capture the field value before and after the change. |

For T1 and T2 run `./gradlew :app:testDebugUnitTest --tests '*SearchViewModelTest'` and check the report contains the expected cases. Before closing, run the project's mandatory suite and T3 with that same build.

---

# A001 · Correction · S2

**13 December 2026 · Review of `candidate-01` · Simulation.** T1 passes. T2 detects that changing the filter replaces `"a "` with `"a"`. The implementer applied D1 but `select` still read the last normalized query. The editable value is recovered in `select` per D2.

**Review of `candidate-02`.** T1 and T2 pass. T3 reproduces text loss when completing an earlier query. S2 stays open. The emulator event order is kept for the next round.

---

# A002 · Correction · S1, S2 · Continues A001

**13 December 2026 · Review of `candidate-02` · Simulation.** The trace shows a late response restores an earlier copy of the full state. D1 is extended in the result handler. The response updates only current results and preserves the text being edited.

**Review of `candidate-03`.** The new T4 test holds the first response until after the filter change. It fails on `candidate-02` and passes on `candidate-03`. In this example T1, T2, T3 and the integrated suite also pass. S1–S3 remain as defined in the base. The A001 pending item is resolved.
