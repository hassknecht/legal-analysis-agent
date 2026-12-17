import Init
import NormConflict

namespace Rights

/- A concrete feature has at least one grant and at least one restriction
   in exactly the same conditional branch. Preserve all rule identifiers. -/
structure Result where
  grants : List Nat
  limits : List Nat
  ruling : Ruling
  deriving DecidableEq

def inspectFeature (s : Situation) (a : Action) (rs : List Rule)
    (es : List Replacement) (f : Feature) : Result :=
  let active := surviving s a rs es
  let gs := (active.filter (permits s a f)).map Rule.id
  let ls := (active.filter (excludes s a f)).map Rule.id
  ⟨gs, ls, classify gs ls⟩

theorem witnessImpliesConflict (gs ls : List Nat) (g l : Nat)
    (hg : g ∈ gs) (hl : l ∈ ls) : classify gs ls = .conflict := by
  cases gs with
  | nil => simp at hg
  | cons _ _ =>
    cases ls with
    | nil => simp at hl
    | cons _ _ => rfl

theorem inconsistentLicense {α : Type}
    (original expanded licensed : α → Prop)
    (grantAll : ∀ x, expanded x → licensed x)
    (limitUse : ∀ x, licensed x → original x)
    (witness : ∃ x, expanded x ∧ ¬ original x) : False := by
  obtain ⟨x, hx, hn⟩ := witness
  exact hn (limitUse x (grantAll x hx))

example : inspectFeature ⟨1, [(3,true)]⟩ .use
    [⟨1,1,.grant,.use,.all,[(3,true)],true,true⟩,
     ⟨2,1,.limit,.use,.original,[],true,true⟩]
    [] ⟨2,false⟩ = ⟨[1],[2],.conflict⟩ := by decide

example : inspectFeature ⟨1, [(3,true)]⟩ .use
    [⟨1,1,.grant,.access,.all,[(3,true)],true,true⟩,
     ⟨2,1,.limit,.use,.original,[],true,true⟩]
    [] ⟨2,false⟩ = ⟨[],[2],.excluded⟩ := by decide

end Rights
