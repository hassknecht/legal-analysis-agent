import Init
import EvidenceDependency

namespace Guard

/- On a ranked DAG the following equations determine a unique affected set
   by induction on rank. Check both directions at every vertex so neither a
   missing downstream task nor an unrelated repeat review can pass. -/
def impactAt (changed affected : List Nat) (edges : List Link) (i : Nat) : Bool :=
  decide (i ∈ changed) ||
  edges.any (fun e => decide (e.1 = i) && decide (e.2 ∈ affected))

def impact (expected changed affected : List Nat) (edges : List Link) : Bool :=
  dependencies expected edges && uniqueIds changed && uniqueIds affected &&
  changed.all (fun i => decide (i ∈ expected)) &&
  affected.all (fun i => decide (i ∈ expected)) &&
  expected.all (fun i => decide (decide (i ∈ affected) = impactAt changed affected edges i))

def current (affected : List Nat) (rows : List Task) : Bool :=
  rows.all (fun r => !(decide (r.key ∈ affected)) || r.rechecked)

theorem affectedExactly (expected changed affected : List Nat) (edges : List Link)
    (h : impact expected changed affected edges = true) (i : Nat) (m : i ∈ expected) :
    decide (i ∈ affected) = impactAt changed affected edges i := by
  have a : expected.all (fun k =>
      decide (decide (k ∈ affected) = impactAt changed affected edges k)) = true :=
    (Bool.and_eq_true_iff.mp h).2
  exact of_decide_eq_true (List.all_eq_true.mp a i m)

theorem downstreamAffected (expected changed affected : List Nat) (edges : List Link)
    (h : impact expected changed affected edges = true) (i j : Nat) (m : i ∈ expected)
    (e : (i,j) ∈ edges) (p : j ∈ affected) : i ∈ affected := by
  have a : edges.any (fun k => decide (k.1 = i) && decide (k.2 ∈ affected)) = true :=
    List.any_eq_true.mpr ⟨(i,j), e, by simp [p]⟩
  have b := affectedExactly expected changed affected edges h i m
  apply of_decide_eq_true
  rw [b]
  unfold impactAt
  rw [a] <;> simp

theorem affectedNeedsReview (affected : List Nat) (rows : List Task)
    (h : current affected rows = true) (r : Task) (m : r ∈ rows)
    (p : r.key ∈ affected) : r.rechecked = true := by
  unfold current at h
  have a := List.all_eq_true.mp h r m
  simpa [p] using a

example : impact [1,2,3,4] [1] [1,2,3] [(3,2),(2,1)] = true := by decide
example : impact [1,2,3,4] [1] [1,2] [(3,2),(2,1)] = false := by decide
example : impact [1,2,3,4] [1] [1,2,3,4] [(3,2),(2,1)] = false := by decide

end Guard
