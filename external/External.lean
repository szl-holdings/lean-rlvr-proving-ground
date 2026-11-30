/-
External dependency ledger for szl-rlvr-proving-ground (hypothesis form).

Pattern absorbed from AxiomMath/erh-totally-real (Apache-2.0, commit c578e9b):
external published-theorem dependencies are declared in exactly ONE place,
each next to its exact source (author, title, venue, theorem number).

This repo renders that doctrine estate-conformantly. The estate axiom gate
(.github/scripts/lean_axiom_gate.py, fail-closed, never weakens) forbids
axiom and constant declarations in tracked files, so external inputs enter
as EXPLICIT hypotheses of the delta theorem, with the citation ledger in
comments directly above. Audit any theorem with #print axioms: the
histogram stays within {propext, Classical.choice, Quot.sound} and nothing
else. external_ledger.py audits the citations mechanically.

The repository does not prove the cited theorems.

The three entries below carry the exact citations of the three published
theorems that AxiomMath/erh-totally-real conditions on (verified against
the published literature, ouroboros v7 lap 1,
wave-logs mesh/2026-11-30/ouroboros/axiom-absorption-1/). They are abstract
hypotheses here to demonstrate the ledger pattern; they are NOT
formalizations of those theorems.
-/

namespace SZL.External

/-- The delta pattern: the repository proves the deduction from explicitly
    declared external hypotheses; the hypotheses stay visible at every use. -/
theorem conditional_delta
    -- External ledger (audited by external_ledger.py):
    --   averagedColmez = X. Yuan, S.-W. Zhang, On the averaged Colmez conjecture, Ann. of Math. (2) 187 (2018), Theorem 1.1
    --   dasguptaKakde = S. Dasgupta, M. Kakde, On the Brumer-Stark conjecture, Ann. of Math. (2) 197 (2023), Theorem 1.3
    --   dkswDyadicUnits = S. Dasgupta, M. Kakde, J. Silliman, J. Wang, The Brumer-Stark conjecture over Z, arXiv:2310.16399v1, Theorem 1.1
    (averagedColmez dasguptaKakde dkswDyadicUnits : Prop)
    (h1 : averagedColmez) (h2 : dasguptaKakde) (h3 : dkswDyadicUnits) :
    averagedColmez ∧ dasguptaKakde ∧ dkswDyadicUnits :=
  ⟨h1, h2, h3⟩

end SZL.External