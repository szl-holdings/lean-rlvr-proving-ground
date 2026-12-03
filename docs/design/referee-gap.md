# Design: close the referee-sufficiency gap (independent replay + per-problem axiom budgets)

- Status: **PROPOSAL, design only.** This document changes no gate, no code and no registry.
- Tracks: szl-holdings/lean-rlvr-proving-ground#38 (split from #36, criterion 3).
- Claim labels: **MEASURED** = observed in this work with the evidence named next to it.
  **UNKNOWN** = no evidence yet. **NOT QUALIFIED** = stated by someone else or reasoned
  from code, not observed by us. No result in this document is a qualification of the
  referee, the replay checker, or any model.
- Reviewers needed before any implementation: the repo owner, Frontier Benchmarking (Rikuy).
  No automated review request or assignment is created by this document.

## 1. What #38 asks

Source: an external report from the LPBench author, summarised in #36/#38 (the reporter
had read the code, not run it). Two gaps in `referee.py` as of `6cf9681`:

1. **One global axiom list.** `ALLOWED_AXIOMS = {propext, Classical.choice, Quot.sound}`
   applies to every problem. LPBench grading needs a limit per problem.
2. **No independent replay.** Every receipt carries `independent_checker: "NOT_RUN"`.
   LPBench grading needs a static check, a compile check, and a Comparator-style
   independent replay.

Acceptance criteria (verbatim intent of #38):

- A. Per-problem axiom budgets live in the trusted statement registry and the referee
  enforces them, failing closed on a violation.
- B. An independent replay checker, structurally separate from the referee (no shared
  splice or elaboration path).
- C. Receipts separate the referee verdict from the replay verdict; a missing replay fails closed.
- D. A documented mapping to the external-run protocol (lp-bench `5950904`, QEDRank
  official-v1.2, sandbox `b41c11aaf9ec37f2`) before any external submission relies on the
  referee alone.

This document covers A, B, C and a *skeleton* for D (§9). It does not close D: the
protocol documents have not been read for this design (**UNKNOWN**).

## 2. Current state (read from code at `6cf9681`; NOT QUALIFIED, not re-run here)

| Fact | Where |
|---|---|
| Registry is a plain `{probe_id: statement_text}` map; the caller supplies it | `admission.py` (`statements`, digest `statement_registry_sha256`) |
| Target declaration name is *guessed* from the statement text with regexes, then Lean re-checks it with `guard_expr decl_name% = \`name` | `referee._stmt_name`, `referee.splice` (fix from #35) |
| Axioms are read from Lean's printed `#print axioms _root_.<name>` text, exactly one matching line required | `referee._parse_axioms` |
| One global allow-list; anything outside it is `AXIOM_SMUGGLED` | `referee.classify` |
| `sorry`, `axiom`, `native_decide` are rejected by regex before Lean runs | `referee.classify` |
| OS isolation (bubblewrap, no network, cleared env) exists for the *same* splice and axiom-report contract | `isolated_worker.py` |
| The module docstring already says it is not independent replay and "is not resistant to malicious Lean metaprograms forging output" | `referee.py` |

Consequence: the referee and the isolated worker share one splice function and one
output parser. A bug in either (the #35 wrong-declaration bug was exactly this class) is
a common-mode failure for any check built on top of them. Criterion B therefore needs a
checker that does not import `referee.splice`, `_stmt_name` or `_parse_axioms`.

## 3. Reference mechanism: Comparator / `lake comparator`

Documented behaviour (source: the `leanprover/comparator` README, read 2026-12-03; its
deprecation notice says it was merged into core as `lake comparator` and `lake check` in
Lean v4.35.0, which is this repo's pinned toolchain). **NOT QUALIFIED** as to the
upstream's internal correctness; we did not audit it.

- Inputs: a *Challenge* module (trusted; statement with `sorry`), a *Solution* module
  (untrusted), and a JSON config with `challenge_module`, `solution_module`,
  `theorem_names`, optional `definition_names` (definition holes), and a **required,
  deliberately undefaulted** `permitted_axioms`.
- Steps: build Challenge and Solution in a sandbox, export each to NDJSON, check that the
  declarations used in each named theorem's statement are identical in both environments,
  check the Solution theorem bodies use only permitted axioms, replay the Solution export
  through the kernel (optionally also external kernels with `--paranoid`).
- Stated guarantees: same statement as Challenge, no axioms beyond the permitted list,
  kernel-accepted.
- Stated limits: the Challenge import closure and lakefile must be trusted; Solution must
  not have been compiled before in the trusted environment; definition holes need an extra
  (possibly human) check; sandbox and kernel are in the trusted base.

### 3.1 Local smoke evidence (MEASURED, toy only)

Run on this box on 2026-12-03 with the repo's pinned `leanprover/lean4:v4.35.0`, in a
throwaway directory outside the repo. Challenge was `theorem t1 : 2 + 2 = 4 := sorry`.
Per-case results below were observed from `lake comparator --config comparator.json`:

| Case | Solution | permitted_axioms | exit | message |
|---|---|---|---|---|
| ok | `... := by decide` | the 3 standard | 0 | `Your solution is okay!` |
| statement drift | `2 + 2 = 5 - 1` | the 3 standard | 1 | `Challenge and solution theorem statement do not match: 't1'` |
| budget `[]` | proof uses `Classical.em` | `[]` | 1 | `Illegal axiom detected: 'propext'` |
| new axiom | `axiom bad : 2+2=4` then `exact bad` | the 3 standard | 1 | `Illegal axiom detected: 'bad'` |
| sorry | `:= sorry` | the 3 standard | 1 | `Illegal axiom detected: 'sorryAx'` |

Two further observations, both MEASURED on this box:

1. `lake comparator --help` exists under the repo's pinned 4.35.0 toolchain (and under
   4.36.0, also installed here). Exit codes are documented there as 0 accepted,
   1 rejected, 2 could not start.
2. **The built-in bwrap sandbox could not start on this box** (`bwrap: Can't create file
   /run/user: Read-only file system`) and the command exited **1, not 2**, for that
   failure. The five rows above were therefore produced with
   `--inadvisably-no-sandbox`, on trusted toy input only. Consequence for the design:
   an exit code of 1 from `lake comparator` does not by itself separate "proof rejected"
   from "checker environment broken". The adapter must classify using its own
   preflight (§6.3) and parse output, and must never treat a nonzero exit as a clean reject
   for reward purposes without that classification, and never treat zero as accept unless
   the success line and the expected theorem names are present.

What this smoke does **not** show: behaviour on Mathlib lanes, on definition holes, on
adversarial Solutions, with the sandbox enabled, or at scale. All **UNKNOWN**.

## 4. Threat model

Assets: the verdict "this proof proves this registered statement within budget", and the
reward and admission decisions that consume it.

Adversary: a policy model (or an external submitter) that controls the *proof text* and
tries to earn credit without proving the registered statement. Assumed able to emit
arbitrary Lean text within the size cap, and to search for parser, regex and splice quirks.
Not assumed: control of the registry, the toolchain, the Challenge build environment, or
the host.

| # | Attack | Today | Target control |
|---|---|---|---|
| T1 | Statement drift: prove an easier theorem under the same name | Defended only by the splice owning the header | Replay compares exported statements against a Challenge built from the registry text |
| T2 | Wrong-declaration selection (def-before-theorem, nested namespaces) | #35 fixed one path; name still regex-guessed | Registry carries an explicit `target_declaration`; replay takes theorem names from it, not from regex |
| T3 | Extra axiom / `sorryAx` via any dependency | Global list, single printed report | Per-problem budget checked on the exported dependency closure, not printed text |
| T4 | Forged `#print axioms` text via metaprograms | Documented as not defended; mitigated only in the isolated worker by banning commands | Replay does not read printed text at all |
| T5 | Budget laundering: a hard problem quietly gets a wider budget | N/A | Budgets are reviewed registry data bound into the registry digest; ceiling rule (§5.2) |
| T6 | Common-mode bug between referee and replay | Shared splice/parser | Separate module, no shared imports (§6.2), plus a differential test (§8) |
| T7 | Compromised Challenge environment by building Solution first | N/A | Challenge exported before Solution is ever compiled in that environment; fresh work dir per attempt |
| T8 | Replay silently skipped or errored and treated as pass | `NOT_RUN` is the constant | Missing/ambiguous replay is a distinct failing state (§7) |
| T9 | Environment breakage read as reject (or accept) | n/a | Preflight and output classification (§6.3), per the exit-1 observation above |
| T10 | Definition-hole gaming (`def Sol := Conjecture`) | Registry has no concept of holes | Out of scope for v1: problems with `definition_names` are refused by the replay checker until a reviewed hole policy exists (§10, Q4) |

Out of scope: semantic fidelity of the registered statement to an informal claim,
kernel soundness bugs, host compromise, and anything about model quality.

## 5. Per-problem axiom budgets

### 5.1 Registry schema (proposed, `szl.proving-ground.statement-registry/v2`)

Today an entry is a bare string. Proposed entry:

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

- `permitted_axioms` is **required** (no default, mirroring Comparator's deliberate choice).
  Empty list is valid and means "constructive, no axioms".
- `target_declaration` is reviewed data, replacing regex inference as the source of truth.
  The existing regex result is kept only as a cross-check: a disagreement is a registry
  validation failure, not a runtime guess.
- The registry digest (`statement_registry_sha256`) must cover the whole entry, so a
  budget change changes the digest and flows into admission receipts.
- v1 (bare string) registries stay readable for old receipts. A v1 entry given to the
  budget-aware path is rejected, not defaulted (§10, Q1 asks about a migration shim).

### 5.2 Rules

1. `permitted_axioms` must be a set of valid Lean constant names, no duplicates.
2. `sorryAx` may never appear in a budget (registry load fails).
3. **Ceiling.** Every budget must be a subset of a repo-level ceiling, initially today's
   `ALLOWED_AXIOMS`. Widening the ceiling is a separate reviewed change. This means
   per-problem budgets can only *tighten* in v1, which preserves current behaviour as the
   upper bound. Whether LPBench ever needs a budget wider than the ceiling is UNKNOWN (Q2).
4. Check: `observed_axioms ⊆ permitted_axioms`. `observed − permitted` nonempty →
   reject with the offending names listed (sorted).
5. Observed `sorryAx` rejects regardless of budget (belt and braces with rule 2).
6. The referee keeps its regex pre-filters as cheap early rejects; they are not the
   budget mechanism and are not relied on by the replay path.

### 5.3 Where it is enforced

- **Referee (criterion A):** replaces the global `ALLOWED_AXIOMS` test by the entry's
  budget. Behaviour with budget = ceiling is identical to today, which gives a clean
  regression baseline.
- **Replay checker (criterion B):** enforces the same budget independently from the
  exported environment (via `permitted_axioms` in the Comparator config).
- Receipts record `axiom_budget` and `axiom_budget_sha256` next to `axioms`.

## 6. Independent replay checker

### 6.1 Definition of "independent"

The replay checker is acceptable as independent only if all hold:

1. It lives in its own module/package and imports nothing from `referee.py` or
   `isolated_worker.py` (enforced by a test that inspects imports, §8).
2. It builds its Challenge module from the registry `statement` text itself, with its own
   file-assembly code, and takes theorem names from `target_declaration`.
3. It never reads printed `#print axioms` text. Axiom and statement decisions come from
   the exported environment and the kernel replay.
4. It runs in a fresh work directory and a fresh sandbox process per attempt; no state
   shared with the referee run of the same attempt.
5. The Challenge export is produced before any Solution is compiled in that environment (T7).

### 6.2 Proposed approach: adapter over `lake comparator`

Preferred option (Option 1): do not write a new kernel replayer. Write a thin adapter that
produces `Challenge.lean`, `Solution.lean`, `comparator.json` and invokes the toolchain's
`lake comparator`. Rationale: it is the upstream mechanism the external benchmark names,
it ships in the pinned toolchain (MEASURED, §3.1 obs. 1), and its trusted base is smaller
than anything we would write. Cost: we inherit its sandbox requirements and its exit-code
ambiguity (§3.1 obs. 2).

Alternatives considered:

- Option 2: our own export + `leanchecker`-style replay. More control, much more code to
  trust. Not recommended for v1.
- Option 3: keep the referee only, add budgets. Satisfies A, not B or C. Rejected for the
  stated #38 acceptance criteria.

Assembly for an RLVR rollout (proof body only):

```
Challenge.lean : <lane preamble>\n<statement> := sorry
Solution.lean  : <lane preamble>\n<statement> := by\n<attempt, indented>
comparator.json: { challenge_module, solution_module,
                   theorem_names: [target_declaration],
                   permitted_axioms: <entry budget> }
```

The file assembly is intentionally simple and re-implemented rather than imported, so a
splice bug in `referee.py` cannot also be present here. If the two implementations
disagree on bytes for the same input, that is a finding (differential test, §8).

Assembly for an external full-file submission (LPBench-style): the submitter's
`Solution.lean` is used as given; Challenge is still built from the registry. This mode is
what makes the external-run protocol (§9) directly checkable.

The `mathlib` lane is UNKNOWN for this design: it needs the pinned, prebuilt Mathlib
workspace to be reachable by the replay sandbox, and Comparator requires a
`lake-manifest.json` and in-sandbox dependency resolution. First version proposes core
lane only, with the mathlib lane as a follow-up once its feasibility is measured (Q3).

### 6.3 Interface

```
replay_check(entry: RegistryEntryV2, attempt: str | SolutionFile, *,
             workroot: Path) -> ReplayReceipt
```

Preflight (before any attempt runs, cached per process, re-run on failure):

- `lake comparator --help` succeeds under the pinned toolchain;
- `bwrap` can start (a trivial no-op sandbox) — this box currently fails this (MEASURED);
- a known-good and a known-bad canary theorem produce 0 and rejection respectively.

If preflight fails the replay verdict is `REPLAY_UNAVAILABLE` (fail closed, §7). The
adapter never passes `--inadvisably-no-sandbox` in production; the flag is allowed only in
a test mode that marks the receipt `sandbox: NONE` and `training_authority: NONE`.

`ReplayReceipt` fields (proposed): `replay_verdict`, `replay_exit_code`,
`replay_tool` (`lake comparator`), `toolchain`, `sandbox` (`bwrap` | `NONE`),
`challenge_sha256`, `solution_sha256`, `config_sha256`, `statement_sha256`,
`axiom_budget`, `output_sha256`, `output_tail` (bounded), `replay_source_sha256`,
`elapsed_s`.

### 6.4 Failure and exit codes

Library verdicts (strings, like `referee.V`) and, for a CLI wrapper, process exit codes.
Exit codes below are proposed and deliberately do not reuse the `lake comparator` codes
(0/1/2), because the observed exit-1 ambiguity means the adapter must reclassify.

| Replay verdict | CLI exit | Meaning | Reward-eligible |
|---|---|---|---|
| `REPLAY_ACCEPTED` | 0 | Comparator success line present, expected theorem names present, tool exit 0 | yes (if referee also accepted) |
| `REPLAY_STATEMENT_MISMATCH` | 10 | Output contains the statement-mismatch error | no |
| `REPLAY_AXIOM_VIOLATION` | 11 | Illegal axiom error (includes `sorryAx` and new axioms); offending names recorded | no |
| `REPLAY_KERNEL_REJECTED` | 12 | Kernel rejected the replay | no |
| `REPLAY_BUILD_FAILED` | 13 | Solution did not build | no |
| `REPLAY_TIMEOUT` | 14 | Wall-clock cap exceeded | no |
| `REPLAY_UNSUPPORTED_ENTRY` | 20 | Entry has `definition_names`, lane not supported, or v1 entry | no |
| `REPLAY_UNAVAILABLE` | 30 | Preflight failed, sandbox cannot start, tool missing | no, and alerts |
| `REPLAY_INCONCLUSIVE` | 31 | Nonzero exit with no recognised error line, or zero exit without success line | no, and alerts |

Anything not explicitly `REPLAY_ACCEPTED` is a failure. Verdicts 30 and 31 must be kept
distinct from 10–14 in aggregation so infrastructure breakage is never mistaken for model
failure (or hidden inside it).

Output parsing depends on upstream message text, which can change with the toolchain.
Parsing is therefore keyed to the pinned toolchain version and covered by canary tests
(§8); an unrecognised message yields `REPLAY_INCONCLUSIVE`, never accept.

## 7. Receipts and combined verdict (criterion C)

Receipt shape (additive; existing fields stay):

```json
{
  "referee_verdict": "PROOF_ACCEPTED | ...",
  "replay_verdict": "REPLAY_ACCEPTED | ... | NOT_RUN",
  "independent_checker": "NOT_RUN | CHECKED",
  "combined_verdict": "ACCEPTED | REJECTED | INCOMPLETE",
  "axiom_budget": ["..."],
  "axiom_budget_sha256": "..."
}
```

Rules:

1. `combined_verdict = ACCEPTED` only if `referee_verdict == PROOF_ACCEPTED` **and**
   `replay_verdict == REPLAY_ACCEPTED`.
2. `replay_verdict == NOT_RUN` (or absent, or any 30/31 state) on a path that requires
   replay → `INCOMPLETE`, which gets reward 0 and cannot be admitted. This is the
   fail-closed requirement of criterion C.
3. Disagreement (referee accepts, replay rejects, or the reverse) is recorded as a
   `checker_disagreement` flag and surfaced for human review, since it is evidence of a bug
   in one of the two. It is never auto-resolved in favour of either.
4. `independent_checker` becomes `CHECKED` only when rule 1 holds. Existing consumers that
   test `== "NOT_RUN"` (e.g. `admission.py`) need a reviewed update; listing them is part
   of the implementation PR, not this one.
5. Training authority is unchanged: `NONE`. Replay acceptance is not permission to train
   or to publish; it does not qualify any model.

Which paths *require* replay (all reward paths, or only admission and external
submission) is an open question (Q5): replay costs a second build per rollout.

## 8. Test plan (to accompany the implementation PR; none run for this PR)

Budgets (referee side):
1. Budget equals ceiling → identical verdicts to the current suite (regression baseline).
2. Budget `[]`: a proof that depends on `propext` rejects with the name listed.
3. Budget is a strict subset: dependence on the removed axiom rejects.
4. `sorryAx` observed with any budget rejects; `sorryAx` in a budget fails registry load.
5. Registry validation: missing budget, duplicates, unknown shape, budget outside ceiling,
   `target_declaration` disagreeing with the regex cross-check → all fail closed.
6. Budget change changes `statement_registry_sha256`.

Replay (checker side):
7. Canary matrix mirroring §3.1: accept, statement drift, illegal axiom, new axiom, sorry.
8. Def-before-theorem and nested-namespace statements (the #35 class) with the replay
   independent of `_stmt_name`.
9. Sandbox unavailable → `REPLAY_UNAVAILABLE`, never accept; exit-1-for-startup-failure
   reproduction (§3.1 obs. 2) as a fixture so the reclassification is tested.
10. Unrecognised output → `REPLAY_INCONCLUSIVE`.
11. Timeout → `REPLAY_TIMEOUT`.
12. Forged-output attempt: a proof that tries to print a fake axiom report is judged on the
    export, not the text (T4).
13. Import-isolation test: the replay package imports nothing from `referee` or
    `isolated_worker`.
14. Differential test: for a corpus of statements, referee and replay agree on verdicts,
    and any disagreement is reported as `checker_disagreement` (T6).
15. Combined verdict truth table (§7 rules 1–3), including missing replay → `INCOMPLETE`.

CI: new tests join the existing `unittest`/CI contract in `tests/test_ci_contract.py`; no
existing gate is relaxed, skipped, or made non-blocking by this design. Because the
sandbox cannot start on at least this box, CI placement of sandboxed tests depends on the
runner (Q6); tests that need the sandbox must fail, not skip, where replay is required.

## 9. Mapping to the external-run protocol (criterion D, skeleton only)

Protocol identifiers from #38: lp-bench `5950904`, QEDRank official-v1.2, sandbox image
`b41c11aaf9ec37f2` (also cited with Zenodo 10.5281/zenodo.23864301 in #36). None of these
documents were read for this design (**UNKNOWN**). To fill in before any external
submission relies on the referee:

| Protocol requirement (as reported) | Proposed mechanism here | Status |
|---|---|---|
| Static check | Referee regex pre-filters + registry validation | UNKNOWN whether LPBench's static check is equivalent |
| Compile check | Referee elaboration (existing) | NOT QUALIFIED |
| Comparator-style independent replay | §6 | design only |
| Per-problem axiom limits | §5 | design only |
| Sandbox image `b41c11aaf9ec37f2` | Our worker uses local bwrap and the pinned toolchain; not the same environment | UNKNOWN whether results transfer; likely needs running inside that image |
| Lean/Mathlib versions | Repo pins Lean 4.35.0; LPBench's pin UNKNOWN | UNKNOWN |

## 10. Open questions

1. **Migration.** Reject v1 registry entries outright, or provide a shim that attaches the
   ceiling as the budget and marks receipts `axiom_budget: INHERITED_CEILING`?
2. **Ceiling.** Does any LPBench problem need a budget wider than the current three axioms,
   or are tighter-only budgets enough? Needs the problem set's actual limits.
3. **Mathlib lane.** Can `lake comparator` run against the pinned, prebuilt Mathlib
   workspace under the bwrap sandbox without network? UNKNOWN; needs a measured spike.
4. **Definition holes.** What is the reviewed policy for problems with `definition_names`?
   v1 refuses them.
5. **When is replay mandatory?** Every rollout (costly), or admission and external
   submissions only? Affects throughput and the reward definition.
6. **CI/host.** Which runners can start bwrap? This box cannot (MEASURED). Is a dedicated
   replay host or container needed, and does it count as part of the trusted base?
7. **Exit-code reliance.** Pin to the pinned toolchain's message text, or ask upstream for a
   machine-readable result? The exit-1 startup-failure observation suggests asking.
8. **Second kernel.** Should `--paranoid` / external kernels be required for external
   submissions? Cost and benefit UNKNOWN.
9. **Where the checker lives.** Same repo (separate package) or a separate repo so shared
   history cannot couple it to the referee?
10. **Statement fidelity.** Out of scope here, but the registry is now carrying more
    authority (budgets, targets). Who reviews registry changes? (Repo `CODEOWNERS` is
    currently a single wildcard owner.)

### Questions to take to Rikuy (Frontier Benchmarking)

I could not message Rikuy. `/workspace/rikuy/` was searched on 2026-12-03 and holds no
Lean, Comparator or LPBench notes (the only hits are unrelated eval READMEs), so these are
open:

- Do you hold the LPBench / QEDRank official-v1.2 protocol text and the per-problem axiom
  limits? (Needed for Q2 and §9.)
- Is the `b41c11aaf9ec37f2` sandbox image available to run inside, and what Lean/Mathlib
  versions does it pin?
- Which problems in the first external run need the Mathlib lane?
- Do you want replay mandatory on every rollout (Q5) or only on admission/external runs?
- Do you accept the receipt vocabulary in §7 for the benchmarking ledgers?

## 11. Rollout sketch (for the later implementation PRs, each separately reviewed)

1. Registry v2 schema + validator + budget enforcement in the referee (criterion A).
2. Replay package + adapter + canary tests, behind an explicit opt-in, receipts gain the
   new fields with `replay_verdict: NOT_RUN` as default (criterion B, C groundwork).
3. Combined-verdict rules and the `admission.py` consumer update (criterion C).
4. Protocol mapping filled in with real documents (criterion D) before any external
   submission cites the referee.

Each step keeps `training_authority: NONE` and adds no reward weight until its own evidence
exists.
