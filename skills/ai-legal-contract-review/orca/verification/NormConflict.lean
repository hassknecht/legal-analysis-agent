import Init
import Permission

/- Only an evidenced, authorized replacement of this specific provision
   matters. Neither document label nor recency creates priority by itself. -/
namespace Rights

structure Replacement where
  winner : Nat
  loser : Nat
  scope : Nat
  authorized : Bool
  verified : Bool

def displaces (s : Situation) (a : Action) (r : Rule)
    (rs : List Rule) (e : Replacement) : Bool :=
  e.authorized && e.verified && decide (e.scope = s.scope) &&
    decide (e.loser = r.id) && decide (e.winner ≠ e.loser) &&
    applies s a r && decide (r.kind ≠ .price) &&
    rs.any (fun w => decide (w.id = e.winner) && applies s a w &&
      decide (w.kind ≠ .price))

def surviving (s : Situation) (a : Action) (rs : List Rule)
    (es : List Replacement) : List Rule :=
  rs.filter (fun r => !(es.any (displaces s a r rs)))

theorem noImpliedPriority (s : Situation) (a : Action)
    (r : Rule) (rs : List Rule) (e : Replacement)
    (h : e.authorized = false ∨ e.verified = false) :
    displaces s a r rs e = false := by
  cases h with
  | inl x => simp [displaces, x]
  | inr x => simp [displaces, x]

theorem unrelatedRuleIntact (s : Situation) (a : Action)
    (r : Rule) (rs : List Rule) (e : Replacement)
    (h : e.loser ≠ r.id) : displaces s a r rs e = false := by
  simp [displaces, h]

inductive Ruling where
  | permitted | excluded | unknown | conflict
  deriving DecidableEq

def classify : List Nat → List Nat → Ruling
  | [], [] => .unknown
  | _ :: _, [] => .permitted
  | [], _ :: _ => .excluded
  | _ :: _, _ :: _ => .conflict

theorem incompatibleReadings (p q : Nat) (ps qs : List Nat) :
    classify (p :: ps) (q :: qs) = .conflict := rfl

end Rights
