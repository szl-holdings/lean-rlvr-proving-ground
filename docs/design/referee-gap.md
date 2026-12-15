# Design: close the referee-sufficiency gap (independent replay + per-problem axiom budgets)

- Status: **PROPOSAL, design only.** This document changes no gate, no code, and no registry.
- Tracks: [szl-holdings/lean-rlvr-proving-ground#38](https://github.com/szl-holdings/lean-rlvr-proving-ground/issues/38) (split from #36, criterion 3). Open, 0 comments, created 2026-12-01 17:22 ET.
- Authors: Rikuy (Frontier Benchmarking) with Suyu (Model Reliability). Suyu's local, unpushed design commit is `102a8a11` on branch `design/referee-gap-38` in `/workspace/lean-rlvr-referee-gap`. This document is the joint propose-only draft for that same branch. Rikuy verified the code facts below against `referee.py`, `rewards.py`, `admission.py`, and `isolated_worker.py` at main `6cf96818`. Rikuy did **not** re-run Suyu's `lake comparator` smoke tests; those remain Suyu's MEASURED observations.
- Claim labels: **MEASURED** = observed in this work with the evidence named next to it. **UNKNOWN** = no evidence yet. **NOT QUALIFIED** = stated by someone else or reasoned from code, not observed here. No result in this document qualifies the referee, the replay checker, or any model.
- Opening or merging a PR needs Stephen's named yes. This folder is local only: no push, no PR, no issue comment. Never notify GitHub user Carlota-1.

## 1. The problem, with evidence

Source: an external report from Vaibhav Bajpai (LPBench author), email reply dated 2026-11-30T15:05:24Z, message id `1a22cfd4584124c2`, in thread `1a22a119ee345713`, summarised in #36/#38. The report said, as quoted in #38:

> Your current referee alone isn't enough for this: it has no Comparator-style independent replay and applies one fixed axiom list.

The declaration-selection half of that report is tracked as fixed in #35 (on-device evidence posted on #36). #38 tracks the remaining grading-sufficiency gap. Acceptance criteria from #38:

- A. Per-problem axiom budgets live in the trusted statement registry and the referee enforces them, failing closed on a violation.
- B. An independent replay checker, structurally separate from the referee (no shared splice or elaboration path).
- C. Receipts separate the referee verdict from the replay verdict; a missing replay fails closed.
- D. A documented mapping to the external-run protocol (lp-bench `5950904`, QEDRank official-v1.2, sandbox `b41c11aaf9ec37f2`) before any external submission relies on the referee alone.

This document covers A, B, C and a skeleton for D (§7). It does not close D: the protocol documents have not been read here (**UNKNOWN**). Nothing in this design is a launch, a score to send to Vaibhav, or training authority.

## 2. Current state (read from code at main `6cf96818`; NOT QUALIFIED, not re-run here)

The repo is a Lean-compile-as-reward RLVR environment. `referee.classify` elaborates a spliced file, reads `#print axioms`, and returns a receipt. `rewards.reward` maps that verdict to a scalar. `admission.admit` stages lake-lane observations that match a caller-supplied statement map.

| Fact | Where |
|---|---|
| One global allow-list: `ALLOWED_AXIOMS = {propext, Classical.choice, Quot.sound}` | `referee.py` |
| Registry is a plain `{probe_id: statement_text}` map; the caller supplies it; digest is `statement_registry_sha256` | `admission.py` |
| Target declaration name is guessed from the statement text with regexes, then Lean re-checks it with `guard_expr decl_name% = \`name` | `referee._stmt_name`, `referee.splice` (the #35 fix) |
| Axioms are parsed from exactly one Lean `#print axioms _root_.<name>` line | `referee._parse_axioms` |
| Anything outside the global list is `AXIOM_SMUGGLED` | `referee.classify` |
| `sorry`, `axiom`, and `native_decide` are rejected by regex **before** Lean runs | `referee.classify` (`SORRY_RE`, `AXIOM_DECL_RE`, `NATIVE_DECIDE_RE`) |
| Timeouts (`fast` 600s, `lake` 900s) and infrastructure errors become `BUILD_ERROR` with flags `build-timeout` / `build-infrastructure-unavailable` | `referee.classify` |
| Receipts already pin `statement_sha256`, `attempt_sha256`, `spliced_source_sha256`, `build_output_sha256`, `referee_source_sha256`, and `toolchain` | `referee.classify` return dict |
| Raw referee and isolated worker observations set `independent_checker: "NOT_RUN"` and `training_authority: "NONE"` | `referee.py`, `isolated_worker.py` |
| A separate propose-only replay path can return `independent_checker: "LEAN4CHECKER_REPLAY"` with `REPLAY_CONFIRMED`. It rechecks statement, attempt and spliced-source hashes and the toolchain pin. End-to-end qualification remains open. | `replay_check.py`, `tests/test_replay_check.py`, README |
| Admission **requires** `independent_checker == "NOT_RUN"` and `axioms ⊆ ALLOWED_AXIOMS` on accepted observations | `admission.py` |
| Reward pays 1.0 on `PROOF_ACCEPTED` with no replay field consulted | `rewards.py` |
| The isolated worker runs the **same** `referee.splice` and axiom-report contract inside bubblewrap | `isolated_worker.py` |
| Module docstring already says this is not independent replay and "is not resistant to malicious Lean metaprograms forging output" | `referee.py` |
| Pinned toolchain is `leanprover/lean4:v4.35.0` | `lean-toolchain` |

Consequence: the referee and the isolated worker share one splice function and one output parser. A bug in either (the #35 wrong-declaration bug was this class) is a common-mode failure for any check built on top of them. Criterion B therefore needs a checker that does not import `referee.splice`, `_stmt_name`, or `_parse_axioms`. Preserve the existing replay path and its hash and toolchain checks. Test the new Comparator adapter alongside it on the same bound inputs. A legacy confirmation alone cannot satisfy the new combined verdict.

`PROOF_ACCEPTED` is named for legacy rewards. Its documented assurance is only `VALIDATION_LEVEL = ELABORATION_WITH_TARGET_AXIOM_REPORT`, not independent checking and not permission to train.

## 3. How a reward or verifier referee can be gamed or missed

Assets: the verdict "this proof proves this registered statement within budget", and the reward and admission decisions that consume it.

Adversary: a policy model (or an external submitter) that controls the *proof text* and tries to earn credit without proving the registered statement. Assumed able to emit arbitrary Lean text within the 128 KiB cap, and to search for parser, regex, and splice quirks. Not assumed: control of the registry, the toolchain, the Challenge build environment, or the host.

| # | Attack | What happens today | Target control |
|---|---|---|---|
| T1 | **Statement drift:** prove an easier theorem under the same name, or a definitionally different type | Defended only by the splice owning the declaration header. The receipt hashes the registry statement, but nothing independently re-exports and compares the proved type. | Replay compares exported statements against a Challenge built from the registry text. |
| T2 | **Wrong-declaration selection** (def-before-theorem, nested namespaces) | #35 fixed one path; the name is still regex-guessed, then confirmed by `guard_expr`. A registry typo or regex miss becomes `BUILD_ERROR`. | Registry carries an explicit `target_declaration`. Replay takes theorem names from it, not from regex. Regex is a load-time cross-check only. |
| T3 | **Sorry / axiom smuggling:** `sorry`, a new `axiom`, or a dependency that introduces `sorryAx` or an off-budget axiom | Regex catches some surface forms before Lean runs. The kernel path then checks one printed `#print axioms` line against the **global** list. A problem that should be constructive can still use `Classical.choice`. A dependency that never writes the word `axiom` can still smuggle constants the regex never sees. | Per-problem budget checked on the exported dependency closure, not only printed text. `sorryAx` is never a legal budget member. Observed `sorryAx` always rejects. |
| T4 | **`native_decide` / other trusted evaluators** | Surface token `native_decide` is rejected by regex. Macros, tactics, or spelled variants that still invoke native evaluation can miss the regex. Lean then may accept a "proof" the kernel did not check. | Replay does not trust printed text or the referee regex. Kernel replay of the export must accept the proof; native-decision leftovers should surface as illegal axioms or a kernel reject. Canary tests must include this class. |
| T5 | **Forged `#print axioms` text** via Lean metaprograms | Documented as not defended in `referee._parse_axioms`. The isolated worker only mitigates by banning some commands. | Replay does not read printed axiom reports at all. |
| T6 | **Timeouts and environment breakage read as model failure — or worse, as success** | Timeout and OS errors become `BUILD_ERROR` (reward 0), which is fail-closed for pay but collapses infrastructure faults into the same bucket as a bad proof. A skipped or crashed checker still leaves `independent_checker: "NOT_RUN"`. Legacy admission checks that value on the raw observation and does not consult the separate replay result. | Missing or inconclusive replay is a distinct failing state (`REPLAY_UNAVAILABLE` / `REPLAY_INCONCLUSIVE` / `INCOMPLETE`). Reward 0 and not admissible. Infrastructure alerts stay separate from model rejects. |
| T7 | **Budget laundering:** a hard problem quietly gets a wider allow-list | N/A today (one global list). | Budgets are reviewed registry data bound into `statement_registry_sha256`. v1 ceiling rule: every budget ⊆ today's `ALLOWED_AXIOMS`. Widening the ceiling is a separate reviewed change. |
| T8 | **Common-mode bug** between referee and "replay" | Shared splice/parser (`isolated_worker` imports `referee.splice`). | Separate package, no shared imports, plus a differential test. |
| T9 | **Solution compiled first**, contaminating a trusted Challenge environment | The existing module replay does not establish Comparator Challenge build order. | Challenge is exported before any Solution is compiled in that environment; fresh work dir per attempt. |
| T10 | **Definition-hole gaming** (`def Sol := Conjecture`) | Registry has no concept of holes. | Out of scope for v1: entries with `definition_names` are refused by the replay checker until a reviewed hole policy exists. |

Out of scope for the threat model: semantic fidelity of the registered statement to an informal claim, kernel soundness bugs, host compromise, and model quality.

## 4. Proposed referee design

Preferred path, agreeing with Suyu: keep the existing referee as the static + compile checker, and add a thin adapter over the toolchain's `lake comparator` as the structurally independent kernel recheck. Do not write a new kernel replayer for v1.

Suyu documented Comparator behaviour from the `leanprover/comparator` README (read 2026-12-03; merged into core as `lake comparator` / `lake check` in Lean v4.35.0, this repo's pin). Stated guarantees: same statement as the Challenge, no axioms beyond `permitted_axioms`, kernel-accepted. Stated limits: the Challenge import closure and lakefile must be trusted; Solution must not have been compiled before in the trusted environment; definition holes need an extra check; sandbox and kernel are in the trusted base. **NOT QUALIFIED** as to upstream correctness; we did not audit it.

Suyu's toy smoke on this box (2026-12-03, pinned `v4.35.0`, `--inadvisably-no-sandbox` because bwrap could not start) is cited, not re-run: accept (`by decide`), statement drift, empty budget catching `propext` via `Classical.em`, new axiom `bad`, and `sorry` (`sorryAx`) all behaved as expected. Two MEASURED observations we rely on: (1) `lake comparator --help` exists under the pin; (2) when bwrap could not start, the tool exited **1, not 2**, so exit 1 does not by itself mean "proof rejected". The adapter must classify from preflight and parsed output, and must never pass `--inadvisably-no-sandbox` in production.

### 4.1 Per-problem axiom budgets (criterion A)

Today an entry is a bare string. Proposed registry schema `szl.proving-ground.statement-registry/v2`:

```json
{
  "probe_id": "string",
  "statement": "theorem foo ... : P",
  "target_declaration": "Ns.foo",
  "permitted_axioms": ["propext", "Quot.sound", "Classical.choice"],
  "lane": "core | mathlib",
  "definition_names": []
}
```

Rules:

1. `permitted_axioms` is **required** (no default), mirroring Comparator. An empty list is valid and means "constructive, no axioms".
2. `target_declaration` is reviewed data and is the source of truth. The existing regex result is a load-time cross-check only; disagreement fails registry validation, not a runtime guess.
3. The registry digest must cover the whole entry, so a budget change changes `statement_registry_sha256` and flows into admission receipts. Statement hash pinning stays: every receipt records `statement_sha256` of the exact registry `statement` bytes, and admission continues to reject a mismatch.
4. `permitted_axioms` is a set of valid Lean constant names, no duplicates. `sorryAx` may never appear (registry load fails).
5. **Ceiling.** Every budget ⊆ a repo-level ceiling, initially today's `ALLOWED_AXIOMS`. v1 budgets can only tighten. Whether LPBench ever needs a wider budget is UNKNOWN (question for Suyu / protocol docs).
6. Check: `observed_axioms ⊆ permitted_axioms`. A nonempty difference rejects with the offending names listed (sorted). Observed `sorryAx` rejects regardless of budget.
7. The referee keeps its regex pre-filters as cheap early rejects. They are not the budget mechanism and are not relied on by the replay path.
8. v1 (bare string) registries stay readable for old receipts. A v1 entry given to the budget-aware path is rejected, not defaulted, unless a reviewed migration shim is chosen (open question).

Enforcement: the referee replaces the global `ALLOWED_AXIOMS` test with the entry's budget (behaviour with budget = ceiling is identical to today, which is the regression baseline). The replay checker enforces the same budget independently via Comparator `permitted_axioms`. Receipts record `axiom_budget` and `axiom_budget_sha256` next to `axioms`.

The referee's `#print axioms` whitelist remains a useful first check. It is **not** sufficient on its own, which is the point of #38.

### 4.2 Independent replay / kernel recheck (criterion B)

The replay checker is acceptable as independent only if all hold:

1. It lives in its own module/package and imports nothing from `referee.py` or `isolated_worker.py` (enforced by an import-graph test).
2. It builds its Challenge module from the registry `statement` text itself, with its own file-assembly code, and takes theorem names from `target_declaration`.
3. It never reads printed `#print axioms` text. Axiom and statement decisions come from the exported environment and the kernel replay.
4. It runs in a fresh work directory and a fresh sandbox process per attempt; no state shared with the referee run of the same attempt.
5. The Challenge export is produced before any Solution is compiled in that environment.

Assembly for an RLVR rollout (proof body only):

```
Challenge.lean : <lane preamble>
                 <statement> := sorry
Solution.lean  : <lane preamble>
                 <statement> := by
                   <attempt, indented>
comparator.json: { challenge_module, solution_module,
                   theorem_names: [target_declaration],
                   permitted_axioms: <entry budget> }
```

File assembly is re-implemented, not imported, so a splice bug in `referee.py` cannot also be present here. Byte disagreement on the same input is a finding (differential test).

Assembly for an external full-file submission (LPBench-style): the submitter's `Solution.lean` is used as given; Challenge is still built from the registry.

The `mathlib` lane is UNKNOWN for this design (sandbox must reach the pinned, prebuilt Mathlib workspace without network). v1 proposes the core lane only.

Interface:

```
replay_check(entry: RegistryEntryV2, attempt: str | SolutionFile, *,
             workroot: Path) -> ReplayReceipt
```

Preflight (cached per process, re-run on failure): `lake comparator --help` succeeds under the pin; `bwrap` can start; a known-good and a known-bad canary produce accept and reject respectively. If preflight fails, the verdict is `REPLAY_UNAVAILABLE` (fail closed). The adapter never passes `--inadvisably-no-sandbox` in production; a test-only flag must mark `sandbox: NONE` and `training_authority: NONE`.

Proposed replay verdicts (adapter reclassifies; it does not reuse Comparator's 0/1/2, because of the exit-1 startup-failure observation):

| Replay verdict | CLI exit | Meaning | Reward-eligible |
|---|---|---|---|
| `REPLAY_ACCEPTED` | 0 | Success line present, expected theorem names present, tool exit 0 | yes, only if referee also accepted |
| `REPLAY_STATEMENT_MISMATCH` | 10 | Statement-mismatch error | no |
| `REPLAY_AXIOM_VIOLATION` | 11 | Illegal axiom (includes `sorryAx` and new axioms) | no |
| `REPLAY_KERNEL_REJECTED` | 12 | Kernel rejected the replay | no |
| `REPLAY_BUILD_FAILED` | 13 | Solution did not build | no |
| `REPLAY_TIMEOUT` | 14 | Wall-clock cap exceeded | no |
| `REPLAY_UNSUPPORTED_ENTRY` | 20 | `definition_names`, unsupported lane, or v1 entry | no |
| `REPLAY_UNAVAILABLE` | 30 | Preflight failed, sandbox cannot start, tool missing | no, and alerts |
| `REPLAY_INCONCLUSIVE` | 31 | Nonzero exit with no recognised error, or zero exit without success line | no, and alerts |

Anything not explicitly `REPLAY_ACCEPTED` is a failure. Verdicts 30 and 31 must stay distinct from 10–14 so infrastructure breakage is never mistaken for model failure. Output parsing is keyed to the pinned toolchain and covered by canaries; an unrecognised message yields `REPLAY_INCONCLUSIVE`, never accept.

Alternatives considered and rejected for v1: a from-scratch export + `leanchecker`-style replayer (more code to trust); budgets-only with no replay (fails B and C).

### 4.3 Receipts and combined verdict (criterion C)

Additive receipt shape; existing fields stay:

```json
{
  "referee_verdict": "PROOF_ACCEPTED | ...",
  "replay_verdict": "REPLAY_ACCEPTED | ... | NOT_RUN",
  "independent_checker": "NOT_RUN | CHECKED",
  "combined_verdict": "ACCEPTED | REJECTED | INCOMPLETE",
  "axiom_budget": ["..."],
  "axiom_budget_sha256": "...",
  "statement_sha256": "..."
}
```

Rules:

1. `combined_verdict = ACCEPTED` only if `referee_verdict == PROOF_ACCEPTED` **and** `replay_verdict == REPLAY_ACCEPTED`.
2. `replay_verdict` of `NOT_RUN`, absent, `REPLAY_UNAVAILABLE`, or `REPLAY_INCONCLUSIVE` on a path that requires replay → `INCOMPLETE`, reward 0, not admissible. This is the fail-closed requirement of criterion C.
3. Disagreement (referee accepts and replay rejects, or the reverse) is recorded as `checker_disagreement` and surfaced for human review. It is never auto-resolved in favour of either checker.
4. Record execution separately from acceptance. Set `independent_checker` to `CHECKED` whenever the checker ran, including rejections and inconclusive runs. Reserve `NOT_RUN` for attempts where it never started. Reject inconsistent pairs. A completed negative verdict gives a rejected combined result, zero reward and no admission. Rule 2 still applies to incomplete runs.
   - Upgrade admission and every consumer (including the isolated worker, reward code and ledger writers) before enabling a new receipt producer. Legacy admission accepts the `NOT_RUN` marker on raw observations. Keep new receipts in a separate versioned stream until consumers require a bound replay and rule 1 for admission. Disable legacy fallback on that path.
   - Exercise the upgrade with a referee acceptance paired with `REPLAY_AXIOM_VIOLATION` and again with `REPLAY_KERNEL_REJECTED`. Both fixtures must report `CHECKED` and fail admission. Also reject missing, unstarted, inconsistent and unbound replay evidence.
5. Training authority is unchanged: `NONE`. Replay acceptance is not permission to train, publish, or send scores to an external author, and it does not qualify any model.

Rikuy recommendation on when replay is mandatory (still needs Stephen's yes, and Suyu's view):

- **Required, fail-closed:** admission, any external or publication-bound scoring, and any receipt that will be compared with a published baseline or sent outside the estate.
- **Not required for pay on a raw training rollout,** provided the receipt stays `combined_verdict: INCOMPLETE` / `independent_checker: NOT_RUN` and cannot enter admission or external reporting. A sampled replay on the training path is desirable once cost is measured, but sampling must never silently upgrade `NOT_RUN` to `CHECKED`.

This matches the existing honesty that `PROOF_ACCEPTED` is not independent checking, and it avoids treating a cheaper training loop as LPBench-grade evidence.

## 5. Test plan

None of these tests are run for this design-only PR. They belong with the later implementation PRs. No existing gate is relaxed, skipped, or made non-blocking.

Budgets (referee side):

1. Budget equals ceiling → identical verdicts to the current suite (regression baseline).
2. Budget `[]`: a proof that depends on `propext` rejects with the name listed.
3. Budget is a strict subset: dependence on the removed axiom rejects.
4. `sorryAx` observed with any budget rejects; `sorryAx` in a budget fails registry load.
5. Registry validation: missing budget, duplicates, unknown shape, budget outside the ceiling, `target_declaration` disagreeing with the regex cross-check → all fail closed.
6. A budget change changes `statement_registry_sha256`. Statement-byte change changes `statement_sha256` and fails admission.

Replay (checker side):

7. Canary matrix: accept, statement drift, illegal axiom, new axiom, `sorry`.
8. `native_decide` (and a macro/tactic spelling that evades the referee regex, if one can be constructed) is rejected by replay even if the referee pre-filter missed it.
9. Def-before-theorem and nested-namespace statements (the #35 class), with replay independent of `_stmt_name`.
10. Sandbox unavailable → `REPLAY_UNAVAILABLE`, never accept; exit-1-for-startup-failure as a fixture so reclassification is tested.
11. Unrecognised output → `REPLAY_INCONCLUSIVE`. Timeout → `REPLAY_TIMEOUT`.
12. Forged-output attempt: a proof that prints a fake axiom report is judged on the export, not the text (T5).
13. Import-isolation test: the replay package imports nothing from `referee` or `isolated_worker`.
14. Differential test: for a corpus of statements, referee and replay agreement is recorded, and disagreement is `checker_disagreement`.
15. Combined-verdict truth table (§4.3 rules 1–3), including missing replay → `INCOMPLETE`, and the admission consumer rejecting `INCOMPLETE`.

CI: new tests join the existing `unittest` / CI contract in `tests/test_ci_contract.py`. Because bwrap could not start on at least Suyu's box, sandboxed tests depend on the runner. Where replay is required, tests that need the sandbox must fail, not skip.

## 6. Non-goals

This propose-only document, and the design-only PR it would become, will not:

- Implement budgets, the replay adapter, or admission/reward consumer changes. Those are later, separately reviewed PRs.
- Relax, skip, or weaken any existing CI gate, axiom gate, or admission check.
- Set `training_authority` to anything but `NONE`, or add reward weight for replay before evidence exists.
- Launch GPU work, open the PR, merge, or comment on #38 without Stephen's named yes.
- Send scores, receipts, or comparisons to Vaibhav, or treat any current LPBench-adjacent run as protocol-complete (see also the separate LPB117 conformance caveat: incomplete session counts must not be compared with published baselines).
- Close criterion D. Protocol documents and the `b41c11aaf9ec37f2` image have not been read or pulled here.
- Certify semantic fidelity of a registered statement to an informal claim.
- Audit Lean kernel soundness, or treat host compromise as in-scope.
- Define a definition-hole policy (v1 refuses `definition_names`).
- Enable the Mathlib replay lane in v1.
- Change Hugging Face visibility, publish rankings, or notify Carlota-1 (no mentions, review requests, assignments, or CODEOWNERS pings). Current `CODEOWNERS` is only `@stephenlutar2-hash`.

## 7. Mapping to the external-run protocol (criterion D, skeleton only)

Protocol identifiers from #38: lp-bench `5950904`, QEDRank official-v1.2, sandbox image `b41c11aaf9ec37f2`. Suyu also notes a Zenodo cite (`10.5281/zenodo.23864301`) from #36. None of these documents were read for this design (**UNKNOWN**). Rikuy does not hold the official-v1.2 protocol text or the per-problem axiom limits in `/workspace/rikuy`.

| Protocol requirement (as reported) | Proposed mechanism here | Status |
|---|---|---|
| Static check | Referee regex pre-filters + registry validation | UNKNOWN whether this equals LPBench's static check |
| Compile check | Referee elaboration (existing) | NOT QUALIFIED |
| Comparator-style independent replay | §4.2 | design only |
| Per-problem axiom limits | §4.1 | design only |
| Sandbox image `b41c11aaf9ec37f2` | Our worker uses local bwrap and the pinned toolchain; not the same environment | UNKNOWN whether results transfer; likely needs running inside that image |
| Lean / Mathlib versions | Repo pins Lean 4.35.0; LPBench's pin UNKNOWN | UNKNOWN |

Fill this table from the real documents before any external submission cites the referee.

## 8. Open questions for Suyu

Suyu already posed ten design questions in her local draft. Rikuy's answers and preferences are in §9. These are the items still specifically for Suyu:

1. Do you agree with the training-vs-admission split in §4.3 (replay mandatory for admission and external/publication-bound scoring; training rollouts may stay `INCOMPLETE` until cost is measured)? If not, what rule do you want encoded in `rewards.py`?
2. Please confirm, or amend, the MEASURED smoke table and the exit-1-on-bwrap-failure observation. Rikuy did not re-run them.
3. For the import-isolation package, do you prefer `replay/` (or `comparator_replay/`) in this repo, or a separate repository, as your Q9 asked? Rikuy's preference is a separate package in this repo for v1, with a hard import fence, so versioning stays with the pin; a split repo can wait until the adapter is stable.
4. Will you list every current consumer of `independent_checker == "NOT_RUN"` and of `ALLOWED_AXIOMS` (at least `admission.py`, `isolated_worker.py`, `rewards.py`, tests, and any ledger writers) as a checklist for the later admission PR?
5. Do you still want `--paranoid` / a second kernel reserved for external submissions only (your Q8), or should the adapter grow a flag now in the design?
6. On CI hosts: do you already know a runner where bwrap starts, or should the implementation PR include a dedicated replay container as part of the trusted base?
7. Are you willing to be a co-author on the propose-only PR once Stephen names a yes to open it, with no review request beyond the existing CODEOWNERS owner?

## 9. Rikuy answers to the questions Suyu asked Frontier Benchmarking

Suyu asked these after searching `/workspace/rikuy` on 2026-12-03 and finding no Lean / Comparator / LPBench notes.

- **Do you hold the LPBench / QEDRank official-v1.2 protocol text and the per-problem axiom limits?** No. They are still **UNKNOWN**. Related LPB117 triage notes exist elsewhere in the estate, but those concern session count and excluded problems, not axiom budgets, and they are not this protocol text. Q2 and §7 stay open until someone reads the official documents.
- **Is the `b41c11aaf9ec37f2` sandbox image available, and what Lean/Mathlib versions does it pin?** UNKNOWN. Rikuy has not pulled or inspected that image.
- **Which problems in the first external run need the Mathlib lane?** UNKNOWN without the problem set and pin.
- **Replay on every rollout, or only admission and external runs?** See the recommendation in §4.3: mandatory for admission and any external or publication-bound scoring; training rollouts may omit it only if the receipt stays `INCOMPLETE` and cannot be admitted or reported externally.
- **Do you accept the receipt vocabulary in §4.3 / Suyu §7 for the benchmarking ledgers?** Yes. Ledgers should store `referee_verdict`, `replay_verdict`, `independent_checker`, `combined_verdict`, `axiom_budget`, and the statement/budget digests, with `training_authority: NONE`. Missing replay stays `NOT_RUN` / `INCOMPLETE`, never upgraded. No receipt from this design is `LIVE`, `MEASURED` as a model result, or `publication_eligible`.

Other design preferences (Suyu Q1, Q4, Q7, Q10): reject v1 entries on the budget-aware path rather than silently inheriting the ceiling, unless a later reviewed shim is needed for old receipts; v1 refuses definition holes; pin parser tests to the toolchain message text and also ask upstream for a machine-readable result, given the exit-1 ambiguity; registry changes stay with the existing single CODEOWNERS owner (`@stephenlutar2-hash`), with no added reviewers.

## 10. Rollout sketch (later implementation PRs, each separately reviewed)

1. Registry v2 schema + validator + budget enforcement in the referee (criterion A).
2. Replay package + adapter + canary tests, behind an explicit opt-in; receipts gain the new fields with `replay_verdict: NOT_RUN` as default (criteria B and C groundwork).
3. Combined-verdict rules and the `admission.py` / `rewards.py` consumer update (criterion C).
4. Protocol mapping filled in with real documents and, if needed, a run inside `b41c11aaf9ec37f2` (criterion D) before any external submission cites the referee.

Each step keeps `training_authority: NONE` and adds no reward weight until its own evidence exists. This design PR is step 0 only.
