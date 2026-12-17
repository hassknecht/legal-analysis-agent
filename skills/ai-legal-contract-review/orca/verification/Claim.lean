import Init
import Applicability
namespace Grounds

-- The evidence concerns the fact itself. A proven defeater defeats the condition.
def signedValue : Assessment → Bool → Docket.Truth
  | .yes, false | .no, true => .yes
  | .no, false | .yes, true => .no
  | _, _ => .unknown

def condition (observed declared : Assessment) (defeater : Bool) : Docket.Truth :=
  if observed = declared then signedValue observed defeater else .unknown

def allConditions : List Docket.Truth → Docket.Truth
  | [] => .yes
  | x :: xs => Docket.both x (allConditions xs)

def phase : List Docket.Truth → Docket.Truth
  | [] => .unknown
  | x :: xs => Docket.both x (allConditions xs)

def ground (basis arose survives enforceable : List Docket.Truth) : Docket.Truth :=
  Docket.outcome (phase basis) (phase arose) (phase survives) (phase enforceable)

theorem disagreement (a b : Assessment) (d : Bool) (h : a ≠ b) :
    condition a b d = .unknown := by simp [condition, h]

theorem establishedDefeater : condition .yes .yes true = .no := by decide

theorem eachPhaseRequired (a b c d : List Docket.Truth)
    (h : ground a b c d = .yes) :
    phase a = .yes ∧ phase b = .yes ∧ phase c = .yes ∧ phase d = .yes :=
  Docket.remedyRequiresAll _ _ _ _ h

theorem noEmptyAccrual (a c d : List Docket.Truth) (h : ground a [] c d = .yes) :
    False := by
  have bad := (eachPhaseRequired a [] c d h).2.1
  change Docket.Truth.unknown = Docket.Truth.yes at bad
  cases bad

end Grounds
