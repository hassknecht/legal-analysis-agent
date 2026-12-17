import Init
import Decision
import LegalRelation
namespace Grounds

-- Exact scope is the reviewed instance of the rule, not its abstract class.
-- Dates are Gregorian ordinals. The reviewed window is inclusive on both ends.
def applicable (target scope : Relation) (checked : Bool)
    (asOf starts ends : Nat) : Docket.Truth :=
  if checked then
    if target = scope ∧ starts ≤ asOf ∧ asOf ≤ ends then .yes else .no
  else .unknown

theorem wrongPartyOrScope (target scope : Relation) (d b e : Nat)
    (h : target ≠ scope) : applicable target scope true d b e = .no := by
  simp [applicable, h]

theorem expiredGround (target scope : Relation) (d b e : Nat) (h : e < d) :
    applicable target scope true d b e = .no := by
  simp [applicable, Nat.not_le.mpr h]

theorem unverifiedRule (target scope : Relation) (d b e : Nat) :
    applicable target scope false d b e = .unknown := by rfl

end Grounds
