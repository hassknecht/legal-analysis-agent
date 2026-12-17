import Init
import TaskCompleteness

namespace Guard

-- (dependent, prerequisite). Smaller numbers are earlier in a topological
-- ordering, so a cycle cannot satisfy all inequalities.
abbrev Link := Nat × Nat

def validLink (expected : List Nat) (e : Link) : Bool :=
  decide (e.1 ∈ expected) && decide (e.2 ∈ expected) && decide (e.2 < e.1)

def dependencies (expected : List Nat) (edges : List Link) : Bool :=
  uniqueIds edges && edges.all (validLink expected)

def evidence (rows : List Task) : Bool :=
  rows.all (fun r => r.known && r.verified)

theorem prerequisiteEarlier (expected : List Nat) (edges : List Link)
    (h : dependencies expected edges = true) (e : Link) (m : e ∈ edges) :
    e.2 < e.1 := by
  have a : edges.all (validLink expected) = true := (Bool.and_eq_true_iff.mp h).2
  have b := List.all_eq_true.mp a e m
  have c : decide (e.2 < e.1) = true := (Bool.and_eq_true_iff.mp b).2
  simpa using c

theorem noUnsupportedTask (rows : List Task) (h : evidence rows = true)
    (r : Task) (m : r ∈ rows) : r.known = true ∧ r.verified = true := by
  unfold evidence at h
  exact Bool.and_eq_true_iff.mp (List.all_eq_true.mp h r m)

example : dependencies [1,2,3] [(3,2),(2,1)] = true := by decide
example : dependencies [1,2] [(2,1),(1,2)] = false := by decide
example : dependencies [1,2] [(3,1)] = false := by decide
example : dependencies [1,2] [(2,1),(2,1)] = false := by decide

end Guard
