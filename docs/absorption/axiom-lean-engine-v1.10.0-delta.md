# Absorption delta: AxiomMath axiom-lean-engine v1.10.0 (2026-12-02)

Upstream release notes (v1.10.0, published 2026-12-02, MIT):

## Added
- ClusterAlgebras (Lean 4.35.0) and Stacks (Lean 4.35.0) hosted environments.

## Changed
- extract_decls / extract_theorems copy fewer unused empty namespace blocks
  into each document content.

## Fixed
- extract_theorems / extract_decls / disprove handle much more deeply nested
  statements before "maximum recursion depth has been reached".
- disprove no longer aborts the whole request when one tactic hits the
  recursion limit; it tries the next tactic.
- remove_comments() no longer misreads primes in names (h) or raw strings.
- have2lemma / sorry2lemma no longer repeat the enclosing namespace in lemma
  names, no longer redeclare universes from the enclosing scope, and add
  "omit ... in" when the scope uses "include" (both previously produced
  non-compiling output).
- normalize no longer turns "variable ... in" and similar non-open "... in"
  commands into file-wide commands; check/normalize are idempotent on
  trailing newlines.

## Estate implications (discovery channel)
- The sorry2lemma/have2lemma compile-output fixes directly improve the planned
  sorry-closer / conjecture-factory workflow on the lutar-lean public corpus
  (theorem2sorry, insert_sorries, extract_proof_states).
- The recursion fixes make proof-state extraction viable on deeply nested
  Mathlib-scale statements.
- ClusterAlgebras and Stacks become selectable discovery environments.

## Governance
- Bridge behavior is UNCHANGED and keyless-fail-closed: no AXLE_API_KEY on
  the estate device; acquisition stays owner-gated. Unknown environment
  identifiers still fail closed via the service error path.
- Two-channel doctrine stands (merged in formal-ai-underwriting): AXLE is the
  fast discovery channel; only the local lake-build kernel-check gates CI.
- Kimi Pro consult KIMI-AXLE-ABSORB-20261204-T14 (nonce echoed):
  q1 GO for this keyless env pin; q2 first keyed uses ranked (a) sorry-closer
  on the public corpus, (b) proof-state dataset generation; q3/q4 confirm the
  certificate and egress doctrine; q5 risk: hosted-service drift, so AXLE
  output stays untrusted until reproduced by local kernel checks.
- Private repo source is never sent to the hosted service; public corpus only.
