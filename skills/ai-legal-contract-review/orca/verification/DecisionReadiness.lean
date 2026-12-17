import Init
import RevisionImpact

namespace Guard

def ready (expected : List Nat) (rows : List Task) (changed affected : List Nat)
    (edges : List Link) (positive : Bool) : Bool :=
  writing expected rows && impact expected changed affected edges &&
  current affected rows && (!positive || evidence rows)

theorem positiveNeedsEvidence (expected : List Nat) (rows : List Task)
    (changed affected : List Nat) (edges : List Link)
    (h : ready expected rows changed affected edges true = true)
    (r : Task) (m : r ∈ rows) : r.known = true ∧ r.verified = true := by
  have a : (!true || evidence rows) = true := (Bool.and_eq_true_iff.mp h).2
  exact noUnsupportedTask rows (by simpa using a) r m

theorem staleBlocks (expected : List Nat) (rows : List Task)
    (changed affected : List Nat) (edges : List Link) (positive : Bool)
    (h : current affected rows = false) :
    ready expected rows changed affected edges positive = false := by
  simp [ready, h]

def legalApproval (_ : Bool) : Bool := false

theorem noDelegatedApproval (b : Bool) : legalApproval b = false := rfl

example : ready [1] [⟨1,true,false,false,false⟩] [] [] [] false = true := by decide
example : ready [1] [⟨1,true,false,false,false⟩] [] [] [] true = false := by decide
example : ready [1] [⟨1,true,true,true,false⟩] [1] [1] [] true = false := by decide
example : ready [1] [⟨1,true,true,true,true⟩] [1] [1] [] true = true := by decide

end Guard
