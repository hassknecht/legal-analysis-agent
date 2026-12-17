import Init

/- The host computes literal checks on the real text. The proposition is
   limited to single-edit reversions and the finite alternatives supplied. -/
namespace LocalEdit

structure Plan where
  exactText : Bool
  targets : Bool
  preserved : Bool
  inScope : Bool
  structureOK : Bool
  cost : Nat
  changes : Nat
  withdrawalSafe : List Bool
  alternatives : List (Nat × Bool)

def necessary (p : Plan) : Bool :=
  decide (p.changes = p.withdrawalSafe.length) &&
  p.withdrawalSafe.all (fun b => !b)

def noBetter (p : Plan) : Bool :=
  p.alternatives.all (fun a => !a.2 || decide (p.cost ≤ a.1))

def passes (p : Plan) : Bool :=
  p.exactText && p.targets && p.preserved && p.inScope && p.structureOK &&
  necessary p && noBetter p

theorem withdrawalFails (p : Plan) (h : passes p = true) (s : Bool)
    (member : s ∈ p.withdrawalSafe) : s = false := by
  have n : necessary p = true :=
    (Bool.and_eq_true_iff.mp (Bool.and_eq_true_iff.mp h).1).2
  have a : p.withdrawalSafe.all (fun b => !b) = true := (Bool.and_eq_true_iff.mp n).2
  have lhs : (!s) = true := List.all_eq_true.mp a s member
  cases s <;> simp_all

theorem costsNoMore (p : Plan) (h : passes p = true) (n : Nat)
    (member : (n, true) ∈ p.alternatives) : p.cost ≤ n := by
  have a : noBetter p = true := (Bool.and_eq_true_iff.mp h).2
  unfold noBetter at a
  have b := List.all_eq_true.mp a (n, true) member
  simpa using b

theorem outsideScopeFails (p : Plan) (h : p.inScope = false) :
    passes p = false := by simp [passes, h]

theorem structureFailure (p : Plan) (h : p.structureOK = false) :
    passes p = false := by simp [passes, h]

example : passes ⟨true,true,true,true,true,0,0,[],[(0,true)]⟩ = true := by decide
example : passes ⟨true,true,true,true,false,1,1,[false],[]⟩ = false := by decide
example : passes ⟨true,true,true,true,true,5,1,[true],[]⟩ = false := by decide
example : passes ⟨true,true,true,true,true,5,1,[false],[(4,true)]⟩ = false := by decide
example : passes ⟨true,true,true,true,true,5,1,[],[]⟩ = false := by decide

end LocalEdit
