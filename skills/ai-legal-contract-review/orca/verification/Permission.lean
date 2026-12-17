import Init

/- A reviewed scope binds the same transaction, time, parties and purpose.
   All identifiers are local natural numbers. A limit excludes actions
   outside its set. A prohibition excludes actions inside its set.
   Neither supplies an affirmative grant. -/
namespace Rights

inductive Action where
  | access | use | sublicense
  deriving DecidableEq

inductive Kind where
  | grant | limit | forbid | price
  deriving DecidableEq

inductive Reach where
  | all | original | named (ids : List Nat)

structure Feature where
  id : Nat
  original : Bool

structure Situation where
  scope : Nat
  facts : List (Nat × Bool)

structure Rule where
  id : Nat
  scope : Nat
  kind : Kind
  action : Action
  reach : Reach
  conditions : List (Nat × Bool)
  operative : Bool
  verified : Bool

def covers (f : Feature) : Reach → Bool
  | .all => true
  | .original => f.original
  | .named ids => decide (f.id ∈ ids)

def applies (s : Situation) (a : Action) (r : Rule) : Bool :=
  r.verified && r.operative && decide (s.scope = r.scope) &&
    decide (a = r.action) && r.conditions.all (fun c => decide (c ∈ s.facts))

def permits (s : Situation) (a : Action) (f : Feature) (r : Rule) : Bool :=
  decide (r.kind = .grant) && applies s a r && covers f r.reach

def excludes (s : Situation) (a : Action) (f : Feature) (r : Rule) : Bool :=
  applies s a r && (match r.kind with
    | .limit => !(covers f r.reach)
    | .forbid => covers f r.reach
    | .grant | .price => false)

theorem forbidCannotGrant (s : Situation) (a : Action) (f : Feature)
    (r : Rule) (k : r.kind = .forbid) : permits s a f r = false := by
  simp [permits, k]

theorem forbidExcludesExactlyItsReach (s : Situation) (a : Action) (f : Feature)
    (r : Rule) (h : applies s a r = true) (k : r.kind = .forbid) :
    excludes s a f r = covers f r.reach := by
  simp [excludes, h, k]

theorem differentActionCannotExclude (s : Situation) (a : Action) (f : Feature)
    (r : Rule) (h : a ≠ r.action) : excludes s a f r = false := by
  simp [excludes, applies, h]

example : excludes ⟨1, []⟩ .use ⟨2, false⟩
    ⟨1, 1, .forbid, .use, .named [2], [], true, true⟩ = true := by decide

example : excludes ⟨1, []⟩ .use ⟨1, true⟩
    ⟨1, 1, .forbid, .use, .named [2], [], true, true⟩ = false := by decide

theorem priceCannotGrant (s : Situation) (a : Action) (f : Feature)
    (r : Rule) (h : r.kind = .price) : permits s a f r = false := by
  simp [permits, h]

theorem accessCannotGrantUse (s : Situation) (f : Feature)
    (r : Rule) (h : r.action = .access) : permits s .use f r = false := by
  simp [permits, applies, h]

theorem useCannotSublicense (s : Situation) (f : Feature)
    (r : Rule) (h : r.action = .use) : permits s .sublicense f r = false := by
  simp [permits, applies, h]

theorem anotherScopeCannotGrant (s : Situation) (a : Action) (f : Feature)
    (r : Rule) (h : s.scope ≠ r.scope) : permits s a f r = false := by
  simp [permits, applies, h]

theorem originalOnlyExcludesNew (s : Situation) (a : Action) (f : Feature)
    (r : Rule) (h : applies s a r = true) (k : r.kind = .limit)
    (m : r.reach = .original) (n : f.original = false) : excludes s a f r = true := by
  simp [excludes, covers, h, k, m, n]

end Rights
