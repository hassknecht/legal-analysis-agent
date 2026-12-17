import Init

/- A completed task can explicitly record an unknown answer. The manifest
   is frozen before reading. The host gives both lists in the same order. -/
namespace Guard

structure Task where
  key : Nat
  finished : Bool
  known : Bool
  verified : Bool
  rechecked : Bool

def uniqueIds {α : Type} [DecidableEq α] : List α → Bool
  | [] => true
  | x :: xs => !(decide (x ∈ xs)) && uniqueIds xs

def writing (expected : List Nat) (rows : List Task) : Bool :=
  !expected.isEmpty && uniqueIds expected &&
  decide (expected = rows.map Task.key) && rows.all Task.finished

theorem missingOrExtraBlocks (expected : List Nat) (rows : List Task)
    (h : expected ≠ rows.map Task.key) : writing expected rows = false := by
  simp [writing, h]

theorem eachTaskFinished (expected : List Nat) (rows : List Task)
    (h : writing expected rows = true) (r : Task) (m : r ∈ rows) :
    r.finished = true := by
  have a : rows.all Task.finished = true := (Bool.and_eq_true_iff.mp h).2
  exact List.all_eq_true.mp a r m

example : writing [] [] = false := by decide
example : writing [1] [⟨1,true,false,false,false⟩] = true := by decide
example : writing [1,1] [⟨1,true,true,true,true⟩,⟨1,true,true,true,true⟩] = false := by decide

end Guard
