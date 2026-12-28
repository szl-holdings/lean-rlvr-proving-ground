# SZL 54-Hour Five-Role Proving Ground — Source and Admission

**Research clock (window 4):** 2026-12-29T17:05:32Z → 2026-12-31T23:05:32Z.
**SOURCE/HARD-GATE STARTED; GPU TRAINING NOT ADMITTED.**

| Window | Source clock (UTC) | Status |
|---|---|---|
| 1 | 2026-11-18T05:05:32Z → 2026-11-20T11:05:32Z | **BLOCKED.** No run was initialized during its hour zero, so 0 of 54 hourly receipts exist. It was not backfilled, replayed or restarted on a shifted clock. Its manifest stays in history at `23c9478`. |
| 2 | 2026-11-19T10:05:32Z → 2026-11-21T16:05:32Z | **BLOCKED.** Merged and scheduled, but both hour-zero firings ran from a cloud session whose laptop commands waited for an approval prompt that no one answered, so no run was initialized. 0 of 54 receipts; not backfilled or replayed. Its manifest stays in history at `a76fe16`. |
| 3 | 2026-11-19T17:05:32Z → 2026-11-21T23:05:32Z | **BLOCKED at 39 of 54.** The scheduled laptop task initialized the run inside hour zero (2026-11-19T17:20:01Z) from the reviewed checkout `1fb6bf9` and recorded hours 0–38; hour 38's receipt is stamped 2026-11-21T07:20:05Z. The laptop then went down before its 07:50Z firing: neither its System nor its Application log has an entry until the next boot at 2026-11-22T21:51:34Z, which logged the previous shutdown as unexpected (EventLog 6008, Kernel-Power 41, no bugcheck, no power-button press; cause UNKNOWN). The window had closed by then. Hours 39–53 do not exist; nothing was backfilled, replayed or restarted on a shifted clock. Its manifest stays in history at `1fb6bf9`. |
| 4 | 2026-12-29T17:05:32Z → 2026-12-31T23:05:32Z | **HOLD_SOURCE_PROPOSAL.** A run may start only during hour zero, `[start, start + 1h)`. Hourly ticks come from the Linux runner's systemd user timer on one always-on host, not from the laptop or a cloud session. Until hour zero is initialized this window has 0 of 54 receipts. |

Window 1 is recorded here, not erased. At `23c9478` the CLI's `init`
accepted any time and opened a fresh 54-hour session from that moment,
outside the manifest window. The session is now bound to
`admission.START`: `init` refuses any time outside hour zero
(`INITIALIZATION_OUTSIDE_SOURCE_HOUR_ZERO`), and `tick` refuses a session
whose recorded window or bootstrap time was moved
(`SESSION_WINDOW_NOT_BOUND_TO_SOURCE`,
`SESSION_BOOTSTRAP_NOT_IN_FIRST_CLOCK_HOUR`).

This extends, without changing its authority, the preexisting
54-hour Ouroboros curriculum (`szl-holdings/szl-gpu-bridge/blob/5d8f6034a84fe37a4116ff9d7cb4a35f7dcbe667/docs/OUROBOROS_CURRICULUM.md`, private repository; link removed):
0–24 hours constitution/Lean, 24–48 hours code/formulas/papers, 48–54 hours
proof and evaluation. Five **logical reviewer seats** are YACHAY (teacher),
KHIPU (rational oracle/receipts), LUTAR (Lean proof referee), HATUN (skeptic,
data and signer), CODEX (code/receipt builder). They can exchange structured
evidence and abstentions, but are **not five verified independent physical
supercomputers or five autonomous LLMs**.

This repository owns the existing `referee.py` + `admission.py`, core-only
`lake build`, hash-chained `chains.py`, and reviewed proof references.
Neither this folder nor the hourly steward may replace those owners with an
unreviewed model-output scorer. An unsigned chain head is **not** a signature
or a trusted proof by itself. Generated Lean must never be executed outside
a separately admitted OS-isolated, credential-free worker.

## Verified source pointers, not indiscriminate corpus ingestion

The immutable `manifest.json` references 11 GitHub **source files at
specific commit and Git blob identities** spanning:

- `lean-rlvr-proving-ground`: exact Probes.lean seed, no extra axioms.
- `szl-gpu-bridge`: 54h schedule and separate Massed/Salad reservations.
- `szl-papers`: published paper index and explicit preprint/hypothesis status.
- `lutar-lean`: **conditional** Theorem U. The reported unconditional
  Λ uniqueness is **false as stated** under A1–A5; do not upgrade it.
- `hatun-mcp`: canonical governed gateway, no retired HF publisher.
- `szl-lake`: owner-controlled receipt store; external trust-head and
  signer checks distinct from SHA256 hash consistency.
- `szl-khipu`: exact rational/Lambda examples and advisory, not proven trust.
- `szl-formulas`: source cookbook software; quarantined executable
  serialization is never loaded.
- `szl-forge`: trainer, rights, independent data and GPU-budget admission.
- `szl-router`: source-only Salad/Massed coexistence advisor, not a scheduler.
- `a11oy`: separate governed product consumer with current public GPU path
  still subject to Access and source-fencing evidence.

All source bytes are **POINTER_ONLY_NO_GRADIENTS**. The pointer list does not
declare that every repository's contents are licensed for derivatives, that
private data is allowed, or that a paper's theorem statement is proven.

The phrase **“codicies”** has no confirmed distinct canonical SZL repository
in the sampled source and is retained as an **unresolved source identity**.
No invented codex is quietly inserted into the training set. The estate-wide
GitHub census and every repository's ownership still need separately
reviewed source, privacy, licensing and split policy.

## Historical mathematics and Lean/Lake

The first-party, exact, small arithmetic witnesses below are not copied from
ancient texts, nor are they proofs of the manuscripts' historiography:

- Egyptian unit fractions and the Horus-Eye 63/64 sum, inspired by
  [the Rhind Papyrus evidence](https://www.open.edu/openlearn/science-maths-technology/mathematics-statistics/egyptian-mathematics/content-section-1.1.1).
- Concrete 3–4–5 and 5–12–13 integer squares, plus equality transitivity,
  inspired by [Euclid's Elements, Book I](https://www.euclids-elements.org/elements/books/bookI/).
- A finite two-axis Lambda-versus-max counterexample (not the full Lutar
  conditional theorem, nor a solution to an open conjecture).
- Signed-governance skepticism: missing external chain head/signer,
  source rights and incompletely sampled Salad groups must remain HOLD.

`probes/Proving54.lean` adds **10** sorry-free, core-only exact statements
as an additional default Lake target pinned to Lean 4 v4.35.0.
`lake build` checks those exact statements, not new scientific claims,
full Euclidean geometry, all of Mathlib or a model's generated proof.
The main `lutar-lean` mathlib package is separately source-owned and must
not have its locked formula membership changed by this project.

## Five real materials challenges remain OPEN

The user previously requested five Discovered Materials open-problem tracks:
cuprate superconductivity; fabrication-to-electrical interface prediction;
quantum chemistry speed/accuracy; light-driven matter; and interfacial heat
transport. Their first-party synthetic Forge task generator exists as a
candidate, **not an independent scientific solution or a runnable approved
training job**. Those tasks must not be marked PASS merely because an
LLM produced plausible text or solved a toy arithmetic question.

The available model scorecard screenshot supplies capability ideas, not
lawful training material, scores verified for SZL, or hidden benchmark keys.
Real validation requires independent source-disjoint experiments, per-family
uncertainty, source copyright/license review, and actual methods/data.

## Local five-role rehearsal

This branch's `proving54/admission.py` reads only its reviewed manifest,
checks exact 54h source/role/schedule/capacity invariants, and runs **seven
original arithmetic sanity checks** with 35 structured messages exchanged
between five simulated reviewer seats. It is a pure Python, standard-library
exercise—**not LLM training, not remote agent communication, not a GPU job**.

    python proving54/admission.py
    python -m unittest discover -s tests -p 'test_proving54_admission.py'
    lake build

The source-only command deliberately returns `release_status: HOLD`
despite passing its little math oracles. The value `five_physical_computers_running:
false` remains part of its output even if every source test is green.
No sandbox code is loaded from an untrusted document or model completion.

## One-shot 54-hour local CPU curriculum rehearsal

The source-controlled `proving54/engine.py` and `proving54/cli.py`
implement a **single-writer, bounded, entirely offline CPU-only**
rehearsal on one already-authorized operator machine. A distinct logical
YACHAY/KHIPU/LUTAR/HATUN/CODEX message is emitted for each exact
first-party test task at every admitted clock hour. A five-feature
logistic abstention policy receives real standard-library SGD updates
from **synthetic oracle labels only**, with source and token-level
confidentiality barriers. This is deliberately not a frontier-model
training job, a physical GPU mesh, a scientific generalization result,
or permission for any gradient admission in Forge.

Unlike the historical brainstorm, this runner has **one manifest**:
`proving54/manifest.json` already signed off by protected GitHub
source checks. It imports and reuses `proving54/admission.py` to reject
modified source/rights/clock/worker assertions. It never creates a
second source-policy authority, scheduler or inference endpoint.

With a fresh, reviewed source checkout and an existing private parent
directory, a responsible operator may initiate exactly one rehearsal, and
only during hour zero of the manifest window.
The CLI reads the **actual UTC clock**; it has no `--clock` spoof
switch. The pure functions accept explicit timestamps for source unit
tests only. A local run path is exclusive; existing runs are never
overwritten:

    python proving54/cli.py doctor
    python proving54/cli.py init --run /private/new-54h-rehearsal
    python proving54/cli.py tick --run /private/new-54h-rehearsal
    python proving54/cli.py status --run /private/new-54h-rehearsal

An operator may call `tick` at most once per **consecutive elapsed
UTC hour**; skipped hours, duplicate hours, source-policy drift, broken
hash chains or a live single-writer lock cause HOLD. One missed hour ends
the run for the CLI: every later `tick` inside the window returns
`SKIPPED_OR_DUPLICATE_HOUR`, and after the window it returns
`OUTSIDE_54H_WINDOW` and changes nothing on disk. The CLI cannot fill the gap, but the engine's pure
`tick` accepts any timestamp and each hour record's `at_utc` is
self-reported and unsigned, so the receipts alone cannot show that a gap was
not filled in later; that rests on operator procedure.

The single-writer lock is an OS lock (`msvcrt.locking` on Windows,
`fcntl.flock` elsewhere) on a file that is never deleted, so a worker that
dies releases it. Each tick inside the window also sets that file's
modification time, so its age says when a writer last held it: an age-based
scan such as forever-home's prod probe, which reports any `*.lock` unchanged
for 24 hours as abandoned work, sees a live run as live, and a finished one
ages normally. A tick writes its hour file before it saves `state.json`;
if that save fails (`HOUR_WRITTEN_STATE_NOT_COMMITTED`) or the process dies,
the next tick inside the window adopts the uncounted hour file only when it
is exactly the next link, written inside its own slot, for this source, and
lists it in `recovered_hours`; if that commit fails too, the tick holds with
`ADOPTED_HOUR_NOT_COMMITTED` and the file stays pending. Anything else,
including a leftover `state.json.temporary`, is moved to `quarantine/` and
never deleted; committed state is untouched, so the same call can still
record its own open slot. Hour files must be named exactly `hour-NN.json`:
a copy such as `hour-01 - Copy.json` holds with `NONCANONICAL_HOUR_FILE`
and nothing is moved. Renames retry for a few seconds on Windows sharing
violations, including the `init` rename of its staging folder and every move
into `quarantine/`.

Every file the run depends on is fsynced before anything names it, and on
POSIX each create or rename is followed by an fsync of its directory, because
only that makes a new name survive a power loss. This is the pattern of
PostgreSQL's `durable_rename()` (`src/backend/storage/file/fd.c` at `38938db`),
LevelDB's `SyncDirIfManifest()` (`util/env_posix.cc` at `2946558`) and SQLite's
`UNIXFILE_DIRSYNC` (`src/os_unix.c` at `ed87e3c`); Pillai et al., *All File
Systems Are Not Created Equal* (OSDI 2014), show how often widely used
applications get such flush and ordering steps wrong. So `init` flushes its three staged files and the
staging folder before the rename and the parent folder after it, a tick
flushes `hours/` before `state.json` names the new receipt, and a quarantine
move flushes `quarantine/` and the run folder. A failed directory flush holds
as `HOUR_WRITTEN_STATE_NOT_COMMITTED`, and the next tick adopts the receipt.
A filesystem that refuses to flush a directory at all (`EINVAL` or `EBADF`, as on
some network and FUSE mounts) is treated as PostgreSQL's `fsync_fname_ext`
treats it: the directory flush is skipped, not failed.
Python cannot open a directory for fsync on Windows; there the engine relies
on NTFS metadata journaling (MODELED, not tested by cutting power), and a
lost final rename is adopted as above. A receipt carries its call's start
time, so the CLI reads the clock again just before writing one: if the hour
changed while the call ran (a held file, a slow disk), it holds with
`SLOT_CHANGED_BEFORE_WRITE` and writes nothing.

Adoption is bounded further. The file must be byte-for-byte the receipt `tick`
would have written for that hour (everything but `at_utc` is recomputed from
the committed state), stamped no earlier than the run's bootstrap and no later
than the adopting call's clock, and it is fsynced before `state.json` names it;
if that flush fails the tick holds with `ADOPTED_HOUR_NOT_COMMITTED` and the
file stays pending. A valid-looking file that fails any of this goes to
`quarantine/`. When the adopting call then holds (for example
`SKIPPED_OR_DUPLICATE_HOUR` because the adopted hour was this slot's own), the
CLI's HOLD line also carries `adopted_uncommitted_hour`. Hour 53 has no later
slot: a receipt left uncommitted there is adopted only by a retry inside that
hour, and once the window closes it stays pending, untouched. Receipts are
unsigned and carry no run identity, so a byte-exact file planted by someone
who can write the run directory looks the same as an interrupted tick's own.

Each receipt
includes source/previous hashes and exact named tasks, but an unsigned
SHA-256 chain is **not proof of author identity**. Success in its
140 regression tests (17 admission, 87 local CPU, 33 Linux runner, 3 Windows
runner), which CI runs on Linux and Windows, does not grant
model deployment authority.

The private hourly steward scheduled outside GitHub may invoke this
*one-shot* command if the authorized device is connected and the
source, budget, training and rights gates still hold; it must never
create another cron/process-loop or skip the unknown state. The
proofing clock ends after 54 hours, but this CPU exercise cannot
silently turn the five **unsolved materials** questions into solved
results, nor certify five physical supercomputers from five roles.

**Training status: NONE.** **Public release: HOLD.**

## Salad + Massed physical pool: no phantom nodes

At the last authorized Massed provider readback recorded when window 1
was written (**2026-11-18 04:51 UTC**; not refreshed for window 2),
the two named nodes were Gate1 **Stopped** and CUDA **Running**. Four
provider instances were visible, **not five verified independent healthy
compute hosts**. The approved Salad watcher was in direct-HF fallback
and did not supply a fresh complete Salad resource census. Earlier desired
or running container counts cannot establish current trainer-process health.

Five compute roles can become five *physical* workers only with **five
distinct instance identities, fresh boot/model/disk/VRAM evidence,
exclusive owners, protected ports, checkpoint durability and a reviewed
per-resource cost cap**. This project does not start/restart Gate1,
create Salad paid replicas, move workloads, install SSH keys, alter
Cloudflare tunnel/Access, weaken role controls, or expose raw GPU ports.

Live training requires the existing Forge student/dataset rights and
immutable revision acceptance, independently sealed holdout, no collision
with Flagship54's stop owner, and the separately approved GPU budget.
Self-generated "dream" output is REVIEW_REQUIRED; only independently
verified and rights-clean traces may enter a later curated curriculum.
No continual-learning update can write into production weights.

## The user's “only pass once all is answered” rule

`PASS` requires **all** of the following, not merely a clock expiry:
54 distinct elapsed hourly receipts with no skipped/duplicated hours;
source and file pins; kernel proof statements and permitted axioms;
all required questions either independently proved or explicitly
refuted by certified counterexample with no unresolved required
obligations; five real independently verified resource identities;
authorized spend/trainer owner and checkpoint backups; source-disjoint
scientific evaluation; current authenticated serving and signer/receipt
authority; owner release approval. Unknown, withheld, non-computable,
independently unverified or actually open scientific targets remain
**HOLD**. Honest abstention can be rewarded for *training behavior* but
is not a mathematical solution or a production promotion.

The window-1 steward (54 occurrences through November 20, 2026) was
disabled after its hour zero passed without a run. Window 2 was lost because
its hourly ticks depended on cloud-session approvals. For window 3 the
reviewed runner `proving54/operator/tick54.ps1` is called by one scheduled
task on the operator laptop at :20 and :50 UTC. It reads the window from the
pinned manifest, refuses a checkout that is not the expected clean commit,
may call `init` only during hour zero and `tick` at most once per call, and
appends one JSON line per call to the ledger beside the run. A pending
uncommitted hour is reported as a retry, not a miss; a run folder that exists
before the window is refused; and after the window the runner only reads
the result (`WINDOW_ENDED` for 54 of 54 hours, else `WINDOW_ENDED_INCOMPLETE`). Scheduling
alone does not prove execution: only the hour files count. No scheduler can
bypass any existing trainer, budget, GPU, publisher or service-control gate.
Window 3 ended at 39 of 54 hours because that one laptop went down (see the
table); 10 of its 80 firings had also been skipped by the runner's own guard,
all for commit headroom under 2 GB. The same laptop's System log records three
more unexpected shutdowns between 2026-12-24 and 2026-12-26.

`proving54/operator/tick54.py` is the same runner for an always-on Linux
host: standard library only, with the same checks, results and exit codes. The
systemd user units in `proving54/operator/systemd/` fire it every 10 minutes;
with hours starting at :05:32, as in every window so far, no firing comes
within 4 minutes of an hour edge (a test checks the pinned manifest). `Persistent=true`
runs a firing missed while the host was down as soon as it is back, and with
lingering enabled the user manager runs without a login. Before hour zero
each firing exits 4 (`SKIP_BEFORE_WINDOW`), which the service counts as
success; every other refusal leaves the unit failed. Both runners start
their record before measuring anything, write `RUNNER_EXCEPTION` (exit 17)
instead of stopping silently, and flush each ledger line to disk, exiting 18
if they cannot. The Linux runner also records each firing's NTP state, boot
id and wall-minus-boot offset, so a reboot or a clock step between two lines
shows; a fault while reading that evidence is recorded, not fatal. It
refuses to `init` on a clock NTP has not synchronized
(`SKIP_CLOCK_UNSYNCED`, exit 19); later hours still tick and record the state,
so a network outage alone cannot end a run whose clock is right. Exactly one
host and one scheduler run a window: never the laptop task and a Linux timer
for the same window. Installing on a host and choosing a window 4 START are
separate, approved steps; with the reviewed commit checked out detached:

    base=~/proving54-window4
    git clone https://github.com/szl-holdings/lean-rlvr-proving-ground "$base/src"
    git -C "$base/src" checkout --detach <reviewed commit>
    git -C "$base/src" rev-parse HEAD > "$base/expected-head"
    python3 -I -B "$base/src/proving54/operator/tick54.py" --expected-head-file "$base/expected-head" --check
    mkdir -p ~/.config/systemd/user
    cp "$base"/src/proving54/operator/systemd/proving54-tick@.* ~/.config/systemd/user/
    systemctl --user daemon-reload
    systemctl --user enable --now proving54-tick@proving54-window4.timer

After a `STOP` result, `systemctl --user disable --now
proving54-tick@proving54-window4.timer` ends the firings; the ledger and run
folder stay.

**Current result: source policy and arithmetic proof staging; physical
five-node mesh, actual 54-hour GPU training, solved grand challenges,
published models and fully answered closure remain UNVERIFIED/HOLD.**
