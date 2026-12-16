import Init

/-!
Design-time model of a necessary-condition check. Run with Lean 4.
The host supplies a fixed manifest and a separately reviewed evidence register.
Each fact is a reviewed disposition of one issue in one scope. A positive source
identifier stands for a traceable basis. The host resolves actual references.
This checks logical dependencies only. It cannot verify source authenticity,
legal interpretation, manifest completeness or equivalence to executable code.
All example identifiers and fact patterns are fictional.
-/
namespace Review
noncomputable section

inductive Phase where
  | basis | arose | survives | enforceable
  deriving DecidableEq

inductive Issue where
  | supply | customerUse | authorization | undertaking | performance | flowDown
  | claim (law remedy basisId : Nat) (phase : Phase)
  deriving DecidableEq

structure Key where
  project : Nat
  version : Nat
  actor : Nat
  recipient : Nat
  scope : Nat
  issue : Issue
  deriving DecidableEq

inductive Finding where
  | met | unmet | excluded
  deriving DecidableEq

structure Record where
  key : Key
  finding : Finding
  source : Nat
  verified : Bool

inductive Status where
  | satisfied | gap | unknown | conflict | inapplicable
  deriving DecidableEq

def found (k : Key) (rs : List Record) (f : Finding) : Bool :=
  rs.any fun r => r.verified && decide (r.source ≠ 0) &&
    decide (k = r.key) && decide (r.finding = f)

def resolve : Bool → Bool → Bool → Status
  | false, false, false => .unknown
  | true, false, false => .satisfied
  | false, true, false => .gap
  | false, false, true => .inapplicable
  | _, _, _ => .conflict

def status (k : Key) (rs : List Record) : Status :=
  resolve (found k rs .met) (found k rs .unmet) (found k rs .excluded)

structure Requirement where
  key : Key
  mayExclude : Bool

def clears (r : Requirement) (rs : List Record) : Bool :=
  match status r.key rs with
  | .satisfied => true
  | .inapplicable => r.mayExclude
  | _ => false

-- A proposal may request a hold. It cannot supply findings or edit the manifest.
structure Proposal where
  claims : List (Key × Status)
  hold : Bool

def passes (required : List Requirement) (rs : List Record) (p : Proposal) : Bool :=
  !p.hold && !required.isEmpty && required.all (fun r => clears r rs)

theorem emptyNeverPasses (rs : List Record) (p : Proposal) :
    passes [] rs p = false := by simp [passes]

theorem everyRequirement (req : List Requirement) (rs : List Record) (p : Proposal)
    (h : passes req rs p = true) (r : Requirement) (hr : r ∈ req) :
    clears r rs = true := by
  have hall : req.all (fun a => clears a rs) = true := (Bool.and_eq_true_iff.mp h).2
  exact List.all_eq_true.mp hall r hr

theorem wrongDirectionOrScope (k : Key) (r : Record) (rs : List Record)
    (h : k ≠ r.key) : status k (r :: rs) = status k rs := by
  simp [status, found, List.any, h]

theorem unverifiedHasNoEffect (k : Key) (r : Record) (rs : List Record)
    (h : r.verified = false ∨ r.source = 0) :
    status k (r :: rs) = status k rs := by
  cases h with
  | inl hv => simp [status, found, List.any, hv]
  | inr hs => simp [status, found, List.any, hs]

theorem exclusionNeedsEvidence (k : Key) (rs : List Record)
    (h : status k rs = .inapplicable) : found k rs .excluded = true := by
  unfold status at h
  cases ha : found k rs .met <;> cases hb : found k rs .unmet <;>
    cases hc : found k rs .excluded <;> simp [ha, hb, hc, resolve] at h ⊢

-- Regardless of the proposal, any non-excludable item needs affirmative evidence.
theorem mustHaveSupport (req : List Requirement) (rs : List Record) (p : Proposal)
    (h : passes req rs p = true) (k : Key) (hr : (⟨k, false⟩ : Requirement) ∈ req) :
    found k rs .met = true := by
  have c := everyRequirement req rs p h _ hr
  unfold clears status at c
  cases ha : found k rs .met <;> cases hb : found k rs .unmet <;>
    cases hc : found k rs .excluded <;> simp [ha, hb, hc, resolve] at c ⊢

theorem absentItemBlocks (req : List Requirement) (rs : List Record) (p : Proposal)
    (k : Key) (hr : (⟨k, false⟩ : Requirement) ∈ req)
    (missing : found k rs .met = false) : passes req rs p = false := by
  cases h : passes req rs p with
  | false => rfl
  | true =>
    have contradiction := (mustHaveSupport req rs p h k hr).symm.trans missing
    cases contradiction

/- A fictional review of an active service. Provider 1 supplies customer 2.
   Customer 2 serves user 3 and has authorized provider 1 to engage vendor 4.
   This example assumes separate proof of acceptance and actual performance
   is required for vendor 4. The required list depends on the decision. -/
def supply : Key := ⟨7, 2, 1, 2, 9, .supply⟩
def customer : Key := ⟨7, 2, 2, 3, 9, .customerUse⟩
def authorization : Key := ⟨7, 2, 2, 1, 9, .authorization⟩
def undertaking : Key := ⟨7, 2, 4, 1, 9, .undertaking⟩
def performance : Key := { undertaking with issue := .performance }
def directChecks : List Requirement := [⟨supply,false⟩, ⟨customer,true⟩]
def vendorChecks : List Requirement :=
  [⟨authorization,false⟩, ⟨undertaking,false⟩, ⟨performance,false⟩]

def yes (k : Key) (id : Nat) : Record := ⟨k,.met,id,true⟩
def draft : Proposal := ⟨[(supply,.satisfied), (undertaking,.satisfied)], false⟩

example : passes directChecks [yes supply 1, yes customer 2] draft = true := by decide
example : passes directChecks [yes customer 2] draft = false := by decide
example : passes directChecks [yes supply 1, ⟨customer,.excluded,3,true⟩] draft = true := by decide
example : passes directChecks [yes supply 1, ⟨customer,.excluded,0,true⟩] draft = false := by decide
example : passes directChecks [⟨supply,.excluded,1,true⟩, yes customer 2] draft = false := by decide
example : status supply [yes {supply with actor := 2, recipient := 1} 1] = .unknown := by decide
example : status supply [yes {supply with version := 1} 1] = .unknown := by decide
example : status supply [yes {supply with scope := 8} 1] = .unknown := by decide
example : status supply [⟨supply,.unmet,2,true⟩] = .gap := by decide
example : status supply [yes supply 1, ⟨supply,.unmet,2,true⟩] = .conflict := by decide

example : passes vendorChecks [yes authorization 1, yes performance 3] draft = false := by decide
example : passes vendorChecks [yes authorization 1, yes undertaking 2] draft = false := by decide
example : passes vendorChecks [yes undertaking 2, yes performance 3] draft = false := by decide
example : passes vendorChecks [yes authorization 1, yes undertaking 2, yes performance 3]
    draft = true := by decide

-- This profile covers appointment. Operational performance is a separate check.
-- The customer authorizes the provider. The provider owes the flow-down duty
-- to the customer. The supplier gives its undertaking to the provider.
def flowKey (a : Key) : Key :=
  {a with actor := a.recipient, recipient := a.actor, issue := .flowDown}

def supplierKey (a : Key) (vendor : Nat) : Key :=
  {a with actor := vendor, issue := .undertaking}

def appointment (a : Key) (vendor : Nat) (rs : List Record) : List Requirement :=
  [⟨{a with issue := .authorization}, false⟩, ⟨flowKey a, true⟩,
   ⟨supplierKey a vendor, decide (status (flowKey a) rs ≠ .satisfied)⟩]

theorem flowRequiresSupport (a : Key) (v : Nat) (rs : List Record) (p : Proposal)
    (required : status (flowKey a) rs = .satisfied)
    (h : passes (appointment a v rs) rs p = true) :
    found (supplierKey a v) rs .met = true := by
  apply mustHaveSupport _ rs p h
  simp [appointment, required]

def appointmentFile (f : Finding) : List Record :=
  [yes authorization 1, ⟨flowKey authorization,f,2,true⟩, ⟨undertaking,.excluded,3,true⟩]

example : passes (appointment authorization 4 (appointmentFile .met))
    (appointmentFile .met) draft = false := by decide
example : passes (appointment authorization 4 (appointmentFile .excluded))
    (appointmentFile .excluded) draft = true := by decide

-- One candidate claim, with claimant as actor and respondent as recipient.
-- An identifier refers to an independently selected law, remedy or legal basis.
structure Claim where
  project : Nat
  version : Nat
  scope : Nat
  claimant : Nat
  respondent : Nat
  law : Nat
  remedy : Nat
  basisId : Nat

def claimKey (c : Claim) (q : Phase) : Key :=
  ⟨c.project,c.version,c.claimant,c.respondent,c.scope,.claim c.law c.remedy c.basisId q⟩

def claimOf (k : Key) : Option Claim :=
  match k.issue with
  | .claim l r b _ => some ⟨k.project,k.version,k.scope,k.actor,k.recipient,l,r,b⟩
  | _ => none

-- An additional finding for any other candidate cannot alter this candidate.
theorem distinctClaim (c d : Claim) (h : c ≠ d) (q t : Phase) (rs : List Record)
    (f : Finding) (id : Nat) (checked : Bool) :
    status (claimKey c q) (⟨claimKey d t,f,id,checked⟩ :: rs) = status (claimKey c q) rs := by
  apply wrongDirectionOrScope
  intro eq
  exact h (Option.some.inj (congrArg claimOf eq))

def claimChecks (c : Claim) : List Requirement :=
  [⟨claimKey c .basis,false⟩, ⟨claimKey c .arose,false⟩,
   ⟨claimKey c .survives,false⟩, ⟨claimKey c .enforceable,false⟩]

def claimPass (c : Claim) (rs : List Record) (p : Proposal) : Bool :=
  decide (c.claimant ≠ c.respondent) && passes (claimChecks c) rs p

theorem eachClaimPhase (c : Claim) (rs : List Record) (p : Proposal)
    (h : claimPass c rs p = true) (q : Phase) :
    found (claimKey c q) rs .met = true := by
  apply mustHaveSupport (claimChecks c) rs p (Bool.and_eq_true_iff.mp h).2
  cases q <;> simp [claimChecks]

def invoice : Claim := ⟨7,2,9,1,2,3,4,5⟩
def claimFile (c : Claim) : List Record :=
  [yes (claimKey c .basis) 1, yes (claimKey c .arose) 2,
   yes (claimKey c .survives) 3, yes (claimKey c .enforceable) 4]

example : claimPass invoice (claimFile invoice) draft = true := by decide
example : claimPass {invoice with law := 8} (claimFile invoice) draft = false := by decide
example : claimPass {invoice with remedy := 8} (claimFile invoice) draft = false := by decide
example : claimPass {invoice with basisId := 8} (claimFile invoice) draft = false := by decide
example : claimPass {invoice with claimant := 2, respondent := 1}
    (claimFile invoice) draft = false := by decide
example : claimPass invoice [yes (claimKey invoice .basis) 1, yes (claimKey invoice .arose) 2,
    yes (claimKey invoice .survives) 3] draft = false := by decide

end
end Review
