import Init
namespace Grounds

-- The host interns identifiers separately for each frozen case. Direction matters.
structure Relation where
  claimant : Nat
  respondent : Nat
  remedy : Nat
  law : Nat
  scope : Nat
  version : Nat
  act : Nat
  deriving DecidableEq

inductive Assessment where
  | yes | no | unknown | conflict
  deriving DecidableEq

def resolveEvidence : Bool → Bool → Assessment
  | true, true => .conflict
  | true, false => .yes
  | false, true => .no
  | false, false => .unknown

def scopeEvidence (target source : Relation) (pro con : Bool) : Assessment :=
  if target = source then resolveEvidence pro con else .unknown

theorem unrelatedEvidence (target source : Relation) (p n : Bool)
    (h : target ≠ source) : scopeEvidence target source p n = .unknown := by
  simp [scopeEvidence, h]

theorem conflictingEvidence (r : Relation) :
    scopeEvidence r r true true = .conflict := by
  simp [scopeEvidence, resolveEvidence]

end Grounds
