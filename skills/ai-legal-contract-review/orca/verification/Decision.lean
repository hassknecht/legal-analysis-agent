import Init

/- Public, fictional decision calculus. The host maps a single frozen scope
   to natural-number issue IDs and verifies sources and role independence.
   This module establishes necessary conditions, never substantive legality. -/
namespace Docket

inductive Exit where
  | unresolved | fixed | existing | accepted | refuted
  deriving DecidableEq, Repr

structure Finding where
  id : Nat
  disposition : Exit
  supported : Bool
  reviewed : Bool
  unchanged : Bool
  wordingFixed : Bool
  businessOK : Bool
  operative : Bool
  sameScope : Bool
  implemented : Bool
  afterEffect : Bool
  authorized : Bool
  exactApproval : Bool
  rebutted : Bool
  deriving Repr

-- Unchanged text, a price concession and a typographical repair cannot close a finding.
abbrev Resolved (f : Finding) : Prop :=
  f.supported = true ∧ f.reviewed = true ∧
    ((f.disposition = .fixed ∧ f.implemented = true ∧ f.afterEffect = true) ∨
     (f.disposition = .existing ∧ f.operative = true ∧ f.sameScope = true ∧
        f.afterEffect = true ∧ f.authorized = true ∧ f.exactApproval = true) ∨
     (f.disposition = .accepted ∧ f.authorized = true ∧ f.exactApproval = true) ∨
     (f.disposition = .refuted ∧ f.rebutted = true))

theorem priceAloneInsufficient (f : Finding) (_ : f.businessOK = true)
    (h : f.disposition = .accepted) (no : f.exactApproval = false) : ¬ Resolved f := by
  simp [Resolved, h, no]

theorem sameTextAloneInsufficient (f : Finding) (_ : f.unchanged = true)
    (h : f.disposition = .existing) (no : f.operative = false) : ¬ Resolved f := by
  simp [Resolved, h, no]

theorem existingDoesNotProveAssent (f : Finding) (h : f.disposition = .existing)
    (no : f.exactApproval = false) : ¬ Resolved f := by
  simp [Resolved, h, no]

theorem wordingNeedsEffectsReview (f : Finding) (_ : f.wordingFixed = true)
    (h : f.disposition = .fixed) (no : f.afterEffect = false) : ¬ Resolved f := by
  simp [Resolved, h, no]

theorem untouchedStillNeedsReview (f : Finding) (_ : f.unchanged = true)
    (no : f.reviewed = false) : ¬ Resolved f := by
  simp [Resolved, no]

theorem openNeverClosed (f : Finding) (h : f.disposition = .unresolved) : ¬ Resolved f := by
  simp [Resolved, h]

-- Universal coverage. A host may not discard either reading or any earlier issue.
def Covered (ids : List Nat) (rows : List Finding) : Prop :=
  ∀ i, i ∈ ids → ∃ f, f ∈ rows ∧ f.id = i ∧ Resolved f

def Ready (prior first second : List Nat) (rows : List Finding) : Prop :=
  Covered prior rows ∧ Covered first rows ∧ Covered second rows ∧
  (∀ f, f ∈ rows → Resolved f)

theorem noSilentLoss (prior first second : List Nat) (rows : List Finding)
    (h : Ready prior first second rows) (i : Nat) (hi : i ∈ prior) :
    ∃ f, f ∈ rows ∧ f.id = i ∧ Resolved f := h.1 i hi

theorem secondCannotBeIgnored (p a b : List Nat) (rows : List Finding)
    (h : Ready p a b rows) (i : Nat) (hi : i ∈ b) :
    ∃ f, f ∈ rows ∧ f.id = i ∧ Resolved f := h.2.2.1 i hi

-- Independent paths for each remedy. Values are established findings at the
-- relevant date. Unknown is different from proven failure.
inductive Truth where
  | yes | no | unknown
  deriving DecidableEq, Repr

def both : Truth → Truth → Truth
  | .no, _ => .no
  | _, .no => .no
  | .yes, .yes => .yes
  | _, _ => .unknown

def eitherPath : Truth → Truth → Truth
  | .yes, _ => .yes
  | _, .yes => .yes
  | .no, .no => .no
  | _, _ => .unknown

def outcome (basis arises survives enforceable : Truth) : Truth :=
  both basis (both arises (both survives enforceable))

theorem bothYes (a b : Truth) (h : both a b = .yes) : a = .yes ∧ b = .yes := by
  cases a <;> cases b <;> simp_all [both]

theorem remedyRequiresAll (a b c d : Truth) (h : outcome a b c d = .yes) :
    a = .yes ∧ b = .yes ∧ c = .yes ∧ d = .yes := by
  have u := bothYes a (both b (both c d)) h
  have v := bothYes b (both c d) u.2
  exact ⟨u.1, v.1, bothYes c d v.2⟩

theorem separateGround (a : Truth) : eitherPath a .yes = .yes := by
  cases a <;> rfl

theorem noInferenceFromUnknown (a b c : Truth)
    (h : outcome a b c .unknown = .yes) : False := by
  have bad := (remedyRequiresAll a b c .unknown h).2.2.2
  cases bad

-- The timeline is a separate obligation from the truth of the results.
abbrev Ordered (q rule applyAt conclusion : Nat) : Prop :=
  q < rule ∧ rule < applyAt ∧ applyAt < conclusion

theorem ruleBeforeConclusion (a b c d : Nat) (h : Ordered a b c d) :
    b < d := Nat.lt_trans h.2.1 h.2.2

-- Runtime certificate uses explicit finite ID vectors and decidable predicates.
-- Matching canonical IDs proves that row order and coverage coincide.
abbrev SameRegister (required submitted : List Nat) : Prop := required = submitted

theorem carriedId (req got : List Nat) (h : SameRegister req got)
    (i : Nat) (hi : i ∈ req) : i ∈ got := by
  change req = got at h
  rw [← h]
  exact hi

example : outcome .yes .yes .unknown .yes = .unknown := by decide
example : outcome .yes .no .unknown .unknown = .no := by decide
example : eitherPath .no .unknown = .unknown := by decide
example : eitherPath .no .yes = .yes := by decide
example : ¬ Ordered 1 3 2 4 := by decide
example : ¬ SameRegister [1,2] [2] := by decide
example : Resolved ⟨1,.fixed,true,true,false,true,false,false,false,true,true,false,false,false⟩ := by decide
example : ¬ Resolved ⟨2,.existing,true,true,true,false,true,false,true,false,true,true,true,false⟩ := by decide
example : ¬ Resolved ⟨3,.accepted,true,true,true,false,true,false,false,false,false,false,false,false⟩ := by decide
example : Resolved ⟨4,.refuted,true,true,true,false,false,false,false,false,false,false,false,true⟩ := by decide
-- Reporting a conflict does not authorize the model to choose one economic term.
abbrev WithinMandate (changes authorized : Bool) : Prop :=
  changes = false ∨ authorized = true

theorem noUnmandatedChange (b : Bool) (h : WithinMandate true b) :
    b = true := by
  cases h with
  | inl bad => cases bad
  | inr ok => exact ok

example : WithinMandate false false := by decide
example : ¬ WithinMandate true false := by decide
example : WithinMandate true true := by decide

end Docket
