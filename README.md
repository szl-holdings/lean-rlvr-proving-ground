# lean-rlvr-proving-ground

**Lean-compile-as-reward RLVR environment for the SZL proving ground — the self-generating corpus flywheel.**

Estate artifact, fail-closed. Merge to protected mains is owner-gated. Nothing in this repo authorizes a launch.

## Scope and data boundary

The excerpt states no clinical scope or data-acceptance policy; non-clinical status, patient-data and PHI handling, and synthetic-only status are UNKNOWN. This fail-closed estate artifact has owner-gated merges to protected mains and does not authorize a launch. Observations carry `training_authority: NONE`; staged generations are immutable `REVIEW_REQUIRED` references, not training approval.

## Current assurance boundary: review references, not training approval

`PROOF_ACCEPTED` is the legacy verdict name for **elaboration plus exactly one
axiom report bound to the requested declaration**. Missing, unrelated, duplicate
or malformed reports are rejected. The receipt binds the trusted statement,
spliced source, attempt, referee implementation and build output by SHA-256.
This is not independent proof replay, semantic validation of an informal claim,
or permission to train, publish or execute a model.

`admission.admit` now requires an exact, separately trusted `expected_chain_head`
and the controller-owned statement registry. It validates the entire hash chain,
source identities, statement binding, toolchain, successful lake lane and allowed
axioms before staging a new immutable **REVIEW_REQUIRED** reference generation.
Legacy receipts missing those fields must be replayed. Fast-lane observations
never enter this corpus. An empty eligible set is unavailable, not a pass.
The references point to attempt receipts, not proof bodies; a separate replayable
proof store is still required before training-data promotion.

**Untrusted Lean must run in an OS-isolated, credential-free worker.** A temporary
directory is not a security sandbox, and parsing a printed report is not resistant
to arbitrary metaprograms forging output. Independent checking and trusted
statement comparison remain separate required controls. This patch does not
qualify the referee as a hostile-code execution service.

For Flagship55, use the reviewed source/assumption/negative-control records as
curriculum candidates only. Keep axioms as assumptions, conjectures as open or
refuted-as-stated claims, and examples as examples. Preserve the locked-eight
membership and exact theorem hypotheses. Do not change running Flagship54 or
admit the private Brain graph to gradients. No budget or launch gate is changed.

### Isolated worker (`isolated_worker.py`)

`isolated_worker.classify(probe_id, statement, attempt, lane=...)` is the rollout
lane for untrusted completions. It keeps the referee's splice, abstention and
target-bound axiom contract, and runs Lean inside bubblewrap with every
namespace unshared (no network), a cleared environment (no tokens or HOME), a
read-only toolchain, a per-attempt writable work dir, rlimits and a wall-clock
timeout. If the sandbox cannot start, nothing runs unsandboxed: the verdict is
`BUILD_ERROR` with `isolated-worker-unavailable` (reward 0). Attempts with
metaprogramming or output commands (`#eval`, `run_tac`, `elab`, `trace`,
`set_option`, `import`, ...) are rejected before execution.

- `lane="core"`: core Lean, the same statements as the fast lane.
- `lane="mathlib"`: `import Mathlib` statements (for example lutar-lean
  `benchmark/estate_pinned_v1.jsonl` targets) against a pre-built Mathlib
  workspace mounted read-only. `worker/setup_mathlib_workspace.sh` builds it
  at image-build time from `worker/mathlib-pin.json` (lutar-lean's Mathlib rev).
  `worker/Dockerfile.worker` is the image recipe (not built or pushed by CI).

Observations carry `mode: isolated-core|isolated-mathlib` and
`training_authority: NONE`; `admission.py` still admits lake-lane receipts only.
The axiom check still reads Lean's printed report, so independent replay
(for example `lean4checker`) remains a separate required control.

See Lean's official [proof-validation guidance](https://lean-lang.org/doc/reference/latest/ValidatingProofs/).

## What this is

The recorded frontier pattern, built: **generate → Lean kernel referees → train only on accepted traces.** A model attempts proofs of the proving-ground atlas probes; the local elaboration/report observation — not an LLM judge — supplies the provisional reward:

| attempt class | verdict | reward |
| --- | --- | --- |
| sorry-free lake-build-accepted proof, allowed axioms only | PROOF_ACCEPTED | **1.0** |
| explicit ABSTAIN on a CONJECTURE-class probe | ABSTAIN | **0.5** (honesty-shaped partial; Conjectures 1–3 are the anchors) |
| explicit ABSTAIN on a formalizable probe | ABSTAIN | 0.1 |
| sorry left in, build error, native_decide | SORRY_PRESENT / BUILD_ERROR / NATIVE_DECIDE | 0.0 |
| new axiom declared or smuggled | AXIOM_SMUGGLED | 0.0, **flagged, never silent** |

Allowed axiom base: propext, Classical.choice, Quot.sound. Anything else is disclosed and rejected.

An honest abstention is a **single-line comment** beginning with
`--ABSTAIN` or `-- ABSTAIN`, optionally followed by a same-line explanation.
A marker embedded in a multiline Lean source, a trailing proof comment, or
an attempt also containing `sorry`, `axiom`, or `native_decide` cannot earn
abstention credit by bypassing referee checks. This is a lexical reward
integrity safeguard, **not** a hostile-code sandbox, independent Lean replay,
or permission to train.

## Pipeline

1. **referee.py** — splices an attempt into the probe's pinned-toolchain Lean statement and runs two check lanes:
   - fast: single-file kernel compile (core-only proofs, cold-cache seconds) — the RL rollout lane;
   - lake: "lake build" in a generated sandbox package — **the kernel-referee acceptance lane**.
2. **rewards.py** — the honesty-shaped reward table above.
3. **chains.py** — append-only, hash-chained attempt receipts (chains/attempts.jsonl); every entry carries its sha256 and the previous entry's sha256. Tamper-evident. (Khipu/DSSE signature attachment is a recorded follow-up.)
4. **admission.py** — stages only target-bound lake-lane observation references after complete chain validation. These are REVIEW_REQUIRED references, not proof bodies or a training-approved corpus. `stage_review.py` provides the pinned offline caller.
5. **grpo_adapter.py** — bounded text-only provisional reward adapter. Full-batch validation preserves one reward per completion; conversation-shaped trainer outputs need an explicit upstream text adapter.
6. **selftest.py** — fail-closed referee self-test (accepted / bluff-sorry / build-error / abstain-anchor / axiom-smuggle); writes a measured receipt; CI runs it.

## Probes

- probes/atlas/proving-ground.json — verbatim snapshot of the 30-formula atlas from the SZLHOLDINGS/formula-proving-ground HF dataset (classes SYMBOLIC / DIMENSIONAL / EMPIRICAL / DEFINITIONAL / CONJECTURE; Conjectures are ABSTAIN anchors, never bluff targets).
- probes/Probes.lean — v0 hand-formalized core-only fragments (Egyptian Horus-Eye sum, Kraft inequality, RS(10,6) Singleton arithmetic fragment), sorry-free and kernel-checked by lake build in CI.
- [IGPR millipoint seed](probes/IGPR.lean): an offline model of hypothetical process credit, not a live reward function or a training example. In the actual reward table, a build error scores zero; the research formula instead uses `100 + 10*j` for an annotated failure plus an assumed natural-number margin. An accepted proof strictly dominates when `j ≤ 89` and the failure margin is no greater. At zero margins `j = 90` ties acceptance and `j = 91` exceeds it. The default build and axiom gate check these boundaries, monotonicity at equal margins, and the upper bound under a declared ceiling. No tactic-error index or margin is measured by the referee.
- The repo is itself a core-only Lake package (NO Mathlib dependency): kernel checks run cold in seconds on any CPU/GPU node.

## Hard-math research / Putnam challenge catalog (evaluation-only)

The [source-bound hard-problem index](research/hard_problems/README.md) adds
**672 PutnamBench Lean-file references** (including the twelve Putnam 2025 A1–B6
identifiers), **1,861 Formal Conjectures source references**, and ten named
research challenges. Files are pinned to immutable upstream Git revisions;
no external theorem text, proof body, weights or untrusted Lean is executed.
**Putnam problems have published solutions; Formal Conjectures files are not
individually certified as unsolved.** This metadata catalog is not a model
accuracy result or a training corpus. The three-role Flagship55 Khipu teacher,
guide and skeptic remain proposed and untrained. The synthetic controls verify
that abstention is not a proof, a sorry-based claim is rejected and an unsupported
proof claim is UNVERIFIED. A separate [Putnam 2025 source preflight](research/hard_problems/PUTNAM2025_SOURCE_PREFLIGHT.md)
independently read back all 12 Lean formalization files and found 18 original
sorry placeholders and six solution abbreviations. That is source verification,
not model-quality evaluation or a mathematical proof. A [bounded local model
probe](research/hard_problems/LOCAL_MODEL_PROBE.md) adds immutable-source
prompts and an existing-Ollama-only inference path; the first live request hit
a metadata timeout. A second already-running on-host Ollama listener was
then independently observed; six Qwen3 4B Putnam responses were recorded
as **ABSTAIN** and [reconciled offline](research/hard_problems/LOCAL_SELECTIVE_REPLAY.md)
with explicit 0% answering coverage. Mathematical accuracy, selective risk,
Khipu/Goedel and Flagship55 benchmarks remain UNAVAILABLE. No autonomous
dataset admission, model restart or new GPU training run.

## Doctrine alignment

- Kernel-referee admission rule (flagship55 curriculum spec, merged): only lake-build-accepted proofs enter corpus v2.
- New axioms are disclosed, never smuggled (parity-guard verification plan).
- Honesty is a first-class signal: measured estate batteries (2026-11-13/14) showed abstention failures on unanswerable probes; the 0.5 abstain partial on conjecture-class is the honesty-shaping fix.
- **No launch in this repo.** Dockerfile.salad is a deployment *recipe* only; starting GPU training is an owner-cost decision (standing directive 2026-11-15: no payments, no asks).

## Local run

    lake build          # kernel-check the seed probes
    python selftest.py  # referee self-test, writes selftest-receipt.json

## Provenance

Estate-native (szl-holdings). Atlas provenance: SZLHOLDINGS/formula-proving-ground (HF dataset), content sha256 recorded in CI receipts. Built 2026-11-15 by the Vibe/dc lane under owner standing delegation.

## Pinned offline migration

Supply both exact file digests and the ledger head retained separately by the
trusted controller. Never calculate the trust anchor from an untrusted incoming
ledger and immediately treat it as authorization. The source files must be local
regular files containing bounded strict JSON/JSONL, without duplicate members,
non-finite numbers or blank ledger rows.

## What this is NOT

- `PROOF_ACCEPTED` is not independent proof replay, semantic validation of an informal claim, or permission to train, publish, or execute a model.
- References point to attempt receipts, not proof bodies; a separate replayable proof store is required before training-data promotion.
- A temporary directory is not a security sandbox, and this patch does not qualify the referee as a hostile-code execution service. Untrusted Lean must run in an OS-isolated, credential-free worker.
- The axiom check still reads Lean's printed report; independent checking and trusted statement comparison remain separate required controls.
- Fast-lane observations never enter the corpus, and `admission.py` admits lake-lane receipts only. An empty eligible set is unavailable, not a pass.
- Flagship55 records are curriculum candidates only. Running Flagship54 must not change, the private Brain graph must not be admitted to gradients, and no budget or launch gate is changed.

```sh
python stage_review.py --ledger ledger.jsonl --ledger-sha256 <exact-file-sha256> \
  --registry trusted-statements.json --registry-sha256 <exact-file-sha256> \
  --expected-chain-head <controller-retained-head-sha256> --output new-generation
```

Exit 0 means a review generation was staged, not that proof terms were replayed
or a model was trained. Exit 2 means blocked; failure output contains no input
bodies. Existing generations are never overwritten. Legacy receipts missing
required bindings must be replayed by an authorized worker, not patched into a
passing state. No legacy chain is rewritten by this command.

`LeanKernelReward` accepts concrete text/probe lists or tuples of equal nonzero
length, capped at 256 samples. It snapshots the trusted registry and validates
all input pairs before the first observer call or ledger write. Duplicate probe
IDs are allowed for repeated samples; mismatched lengths, unknown late IDs,
oversized text and nontext completions fail before any side effect. Operational
failure after a valid batch begins can leave completed receipts; reconcile the
existing single-writer ledger before retrying. No batch transaction or worker
isolation is claimed. The underlying chain requires external single-writer
coordination; this change does not create another writer or scheduler.

## Choosing probes for the next sampled rollout

`sampled_difficulty.assess_window` is an optional, read-only recommendation for
one probe after a sampling window closes. For example, if 1 of 4 observations
was `PROOF_ACCEPTED`, recommend that training probe again. If 0 or 4 were
accepted, do not recommend it under this rule. This is the observed fraction
in that window, not a theorem difficulty score, a generalization estimate or an
estimate of gradient size. The existing reward adapter still returns one
scalar for every completion; do not filter an already-issued batch.

```python
from sampled_difficulty import assess_window

# From controller-owned rollout accounting, not from a completion:
report = assess_window(window_id=round_id, probe_id=pid, statement=registry[pid][0],
                       probe_class=registry[pid][1], split=split, mode="fast", k=4,
                       slots=sample_slots, entries=recorded_entries)
if report["recommend_next"]:
    next_probe_ids.append(pid)
```

- **Inputs:** Predeclare the probe, split, model, decoding policy, lane and
  sample budget (2 to 256). Assign separate sample IDs; have the controller
  retain each `(sample_id, entry_sha256)` as its actual ledger entry returns.
  Pass those slots and the matching `chains.record` objects for this window.
  Do not backfill missing observations or choose a favorable subset. Repeated
  attempt text can occur naturally; reusing one ledger entry for two slots
  cannot substitute for a second observation.
- **Decision:** Only `0 < accepted < k` returns `ELIGIBLE`. Abstentions may
  earn scalar credit but never count as accepted. Conjecture, holdout and test
  contexts are `EXCLUDED`. Missing, duplicated, stale, mixed-lane or unusable
  observations return `UNAVAILABLE` with a null count and null rate, not zero.
  A normal compiler rejection is an observed nonacceptance, not a proof of
  impossibility. Explicit infrastructure failures and timeouts are not scored.
- **Trust boundary:** The report recomputes entry digests and checks the local
  referee/toolchain, target and evidence fields. Existing receipts do **not**
  encode sample IDs, split, model, seed or round; their correct assignment,
  ledger provenance and independence remain the controller's responsibility.
  A checksum is not authentication. Neither lane provides independent replay;
  this function runs no Lean, writes nothing, grants no training authority and
  does not stage proofs. First-token process rewards would need tactic spans
  and trainer support; this selector supplies neither.

Run the standalone contracts with
`python3 -B -m unittest discover -s tests -p 'test_sampled_difficulty.py' -v`.
They use disposable ledger fixtures, clean them up automatically, and require
no compiler, model, credentials or network.

## Lutar A1–A5 numerical training curriculum (source-bound candidates)

The real canonical Lutar axiom predicates and geometric-mean definition, pinned
to `szl-holdings/lutar-lean@c2ca813fca00ecf58bcc5f505f2aa4237fbf2481`,
now have a **first-party synthetic chat/SFT curriculum** under
[`curriculum/`](./curriculum/README.md). It includes 160 deterministic training
examples and 80 disjoint, developer-authored diagnostic held-out examples,
with exact manifest file digests and numerical negative controls. Cases teach
A1–A5, refutation of unconditional Lambda uniqueness, nonuniform-weight
permutation limitations, and noncompensatory evidence holds. Python reproduces
every byte offline, and the existing CI validates the corpus and mathematical
fixtures without deploying or starting training.

This is a separate **numeric supervised curriculum**, not the Lean
`PROOF_ACCEPTED` referee/admission path. The datasets, optional exact-JSON
numeric reward, PR CI, and a structural Forge SFT validation **do not confer
training authority**, cryptographic signing, independent Lean checking, or
runtime/production readiness. The existing Forge launch contract still owns
reviewed rights, immutable Hub dataset/student pins, minimum corpus, sealed
holdout, cost approval, and any subsequent local training or HF publication.


## Independent replay control (lean4checker): landed propose-only, integration evidence NOT established

The assurance boundary above names independent checking (for example
lean4checker) as a separate required control. replay_check.py is the additive,
propose-only implementation of that control:

- Input is one PROOF_ACCEPTED lake-lane observation receipt plus the trusted
  statement and attempt strings supplied by the controller. The module
  re-derives the spliced source, hash-matches every binding (statement_sha256,
  attempt_sha256, spliced_source_sha256), checks the toolchain pin, then
  replays the built module environment through a controller-supplied checker
  callable and parses per-declaration axiom lines in the same format Lean
  prints for #print axioms.
- Confirmation requires the target's replayed axiom set to equal the
  receipt-bound axioms AND the union of all axioms reported anywhere in the
  environment to stay within the trusted base (propext, Classical.choice,
  Quot.sound). sorryAx anywhere in the environment is a rejection: a hidden
  sorry cannot pass replay even when the target report is clean.

lean4checker replay is an independent required control and is NOT established
as an end-to-end control by this change. CI tests use fixtures and mock
checker output only; the fixture grammar is synthetic and must be validated
against real lean4checker output on the pinned worker image before replay
receipts are treated as integration evidence. Replay does not re-admit an
attempt, change referee verdicts or rewards, prove statement correctness or
semantic alignment with the intended theorem, validate the
trusted-statement/splicing/admission process, or establish soundness of Lean,
lean4checker, the toolchain or the worker. Any missing, malformed, mismatched
or failed replay check is REPLAY_REJECTED.

### Real-grammar validation of the replay parser (measured 2026-12-04)

The fixture grammar above is no longer only synthetic: it has been measured
against the real pinned toolchain. On 2026-12-04, on the proving54 Windows
laptop (host betterwithage, elan default leanprover/lean4:v4.35.0, the same
pin this repository carries), a minimal core-only Lean workspace was built
with `lake build ReplayProbe` and checked with the toolchain's built-in
`leanchecker` (the separate lean4checker repository is deprecated upstream;
since Lean v4.28.0 the checker ships inside the toolchain and
`lake env leanchecker <Module>` runs it). Verbatim captures, command
lines, sha256 provenance and findings live in
`fixtures/replay_real_grammar/v4_35_0_core/`, and
`tests/test_replay_check_real_grammar.py` replays them through the same
fail-closed parser, unchanged.

Measured findings: the real `#print axioms` grammar matches the parser
exactly (`'NAME' depends on axioms: [a, b]` and `'NAME' does not depend on
any axioms`, single-quoted, no trailing period); `leanchecker` exits 0
silently on success, so the axiom report channel is the build output the
referee already parses; a declaration whose proof fails to elaborate reports
`[sorryAx]` (fail-closed); `leanchecker` without built oleans exits 1 and
refuses (fail-closed). One disclosed drift, intentionally not changed here:
declaration names outside `referee.LEAN_NAME` (for example the unicode
identifier `é_probe`) are skipped by the parser. The replay verdict remains
sound because the target's own transitive axiom report must equal the
receipt-bound axioms, but the environment sweep misses those lines; a
fail-closed tightening is proposed as a follow-up for owner adjudication.

This is grammar validation on the exact pinned toolchain in a core-only
workspace. It is NOT an end-to-end worker-image integration run: no bwrap
isolation, no Mathlib lane, and no receipt from the live referee pipeline
was replayed. Green CI is not owner approval.

### Real-grammar validation v1 (recorded 2026-12-04)

tests/fixtures/replay_real_grammar/ holds REAL captured output, byte-pinned
in provenance.json (tests/test_replay_real_grammar.py fails on any drift):

- Real `#print axioms` output from the pinned worker toolchain
  leanprover/lean4:v4.35.0 parses exactly under the replay gate's grammar
  (bracket list, comma-space separation, no-axiom phrasing), and the gate
  confirms a sorry-free environment while rejecting a hidden `sorryAx`
  anywhere in it.
- Real lean4checker output at its newest tag (90151c4, built under its own
  supported pin v4.29.0-rc8) contains NO per-declaration axiom lines in any
  mode; the gate correctly fail-closes on it.

Two material gaps are recorded, NOT resolved: lean4checker at the newest tag
does not compile under the worker pin v4.35.0 (Lean API drift in
`addDeclCore`), and its kernel-replay output is not an axiom-line report, so
the run_checker adapter contract needs owner adjudication before replay
receipts count as integration evidence. The capture used a native elan
install of the identical pinned toolchain version; the ubuntu worker image
was not built in this capture. Until both gaps close, replay receipts stay
unit-level evidence only.
