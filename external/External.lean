/-
External dependency ledger for szl-rlvr-proving-ground.

Pattern absorbed from AxiomMath/erh-totally-real (Apache-2.0, commit c578e9b):
external inputs enter as axioms/constants in EXACTLY ONE file, each next to its
exact source (author, title, venue, theorem number). Public theorems depend on
these declared inputs and nothing else. Audit any theorem with
#print axioms and inspect the dependency set.

The repository does not prove the cited theorems.

The three entries below carry the exact citations of the three published
theorems that AxiomMath/erh-totally-real conditions on (verified against the
published literature, ouroboros v7 lap 1,
wave-logs mesh/2026-11-30/ouroboros/axiom-absorption-1/). They are abstract
constants here to demonstrate the ledger pattern; they are NOT formalizations
of those theorems.
-/

namespace SZL.External

/-- X. Yuan, S.-W. Zhang, "On the averaged Colmez conjecture",
    Annals of Mathematics (2) 187 (2018), no. 2, Theorem 1.1. -/
constant averagedColmez : Prop

/-- S. Dasgupta, M. Kakde, "On the Brumer-Stark conjecture",
    Annals of Mathematics (2) 197 (2023), Theorem 1.3. -/
constant dasguptaKakde : Prop

/-- S. Dasgupta, M. Kakde, J. Silliman, J. Wang, "The Brumer-Stark
    conjecture over Z", arXiv:2310.16399v1, Theorem 1.1. -/
constant dkswDyadicUnits : Prop

/-- The delta pattern: the repository proves the deduction from explicitly
    declared external hypotheses; the hypotheses stay visible at every use. -/
theorem conditional_delta
    (h1 : averagedColmez) (h2 : dasguptaKakde) (h3 : dkswDyadicUnits) :
    averagedColmez ∧ dasguptaKakde ∧ dkswDyadicUnits :=
  ⟨h1, h2, h3⟩

end SZL.External