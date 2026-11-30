# Absorption study: AxiomMath axiom-lean-engine + erh-totally-real (v7 lap 1)

Source of patterns (LICENSE audit complete before absorption):
- github.com/AxiomMath/axiom-lean-engine, MIT, 190 stars, arXiv 2606.26442
- github.com/AxiomMath/axle-mcp-server, MIT, 38 stars
- github.com/AxiomMath/erh-totally-real, Apache-2.0, commit c578e9b

Zero source code copied. Patterns absorbed, AxiomMath cited throughout:
1. verify_proof(formal_statement, content, environment) -> okay + structured
   messages: reimplemented stdlib-only in axle_bridge.py, fail-closed.
2. Shareable verification receipts (share_url + request_id): carried through
   into the append-only sha256-chained receipt ledger.
3. Conditional-formalization doctrine (erh-totally-real external.lean),
   rendered estate-conformantly in external/External.lean: the estate axiom
   gate (fail-closed, kernel-verified, never weakens) forbids axiom and
   constant declarations in tracked files, so each external input enters as
   an EXPLICIT hypothesis of the delta theorem with its citation in the
   ledger comments directly above, and the axiom histogram stays within
   {propext, Classical.choice, Quot.sound}.
4. external_ledger.py audits the doctrine mechanically (citation + year +
   disclosure), emitting a receipt.

The three citations carried in the ledger are the exact three published
theorems AxiomMath/erh-totally-real conditions on, verified against the
literature during ouroboros v7 lap 1:
- X. Yuan, S.-W. Zhang, On the averaged Colmez conjecture, Ann. of Math. 187 (2018), Thm 1.1
- S. Dasgupta, M. Kakde, On the Brumer-Stark conjecture, Ann. of Math. 197 (2023), Thm 1.3
- S. Dasgupta, M. Kakde, J. Silliman, J. Wang, The Brumer-Stark conjecture over Z,
  arXiv:2310.16399v1, Thm 1.1

Receipts: HF wave-logs mesh/2026-11-30/ouroboros/axiom-absorption-1/ (7 files,
readback TRUE). AXLE API key acquisition stays owner-gated; until then the
bridge returns UNAVAILABLE fail-closed rather than fabricating results.