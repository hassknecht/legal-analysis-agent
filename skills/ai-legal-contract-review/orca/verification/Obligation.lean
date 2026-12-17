import Init

/- Directed evidence and decision-specific predicates for one service chain.
   Names and locators stay with the host. Distinct identifiers have distinct
   indices within each certificate. -/
namespace Duty

structure Key where
  project : Nat
  version : Nat
  scope : Nat
  actor : Nat
  recipient : Nat
  kind : Nat
  deriving DecidableEq

def matchesKey (expected actual : Key) (checked : Bool) : Bool :=
  checked && decide (expected = actual)

theorem otherRelationIgnored (e a : Key) (v : Bool) (h : e ≠ a) :
    matchesKey e a v = false := by simp [matchesKey, h]

theorem wrongActorIgnored (e a : Key) (v : Bool) (h : e.actor ≠ a.actor) :
    matchesKey e a v = false := by
  apply otherRelationIgnored
  intro same
  exact h (congrArg Key.actor same)

inductive Mark where
  | yes | no | unknown | conflict
  deriving DecidableEq

def resolve : Bool → Bool → Mark
  | true, true => .conflict
  | true, false => .yes
  | false, true => .no
  | false, false => .unknown

def held (m : Mark) : Bool := decide (m = .yes)

-- Exemption from flow-down requires positive evidence of non-application.
def onward (flow undertaking : Mark) : Bool :=
  decide (flow = .no) || (held flow && held undertaking)

theorem undertakingRequired (u : Mark) (h : onward .yes u = true) :
    u = .yes := by
  cases u <;> simp_all [onward, held]

structure Record where
  framework : Mark
  supply : Mark
  contract : Mark
  regulatory : Mark
  downstream : Mark
  authorization : Mark
  flowDown : Mark
  undertaking : Mark
  performance : Mark
  payment : Mark
  paymentBasis : Mark
  paymentRegulatory : Mark

def activate (r : Record) : Bool :=
  held r.framework && held r.supply && held r.contract && held r.regulatory &&
  held r.downstream && held r.authorization && onward r.flowDown r.undertaking &&
  held r.performance

theorem activationNeedsBoth (r : Record) (h : activate r = true) :
    r.contract = .yes ∧ r.regulatory = .yes := by
  constructor
  · cases hc : r.contract <;> simp_all [activate, held]
  · cases hc : r.regulatory <;> simp_all [activate, held]

theorem approvalIsNotPerformance (r : Record) (h : activate r = true) :
    r.performance = .yes := by
  cases hp : r.performance <;> simp_all [activate, held]

-- A verified absence of the payment is a separate outcome, not permission to pay.
inductive Decision where
  | framework | activation | settlement
inductive Result where
  | met | pending | notTriggered
  deriving DecidableEq

def assess (d : Decision) (r : Record) : Result :=
  match d with
  | .framework => if held r.framework then .met else .pending
  | .activation => if activate r then .met else .pending
  | .settlement =>
    match r.payment with
    | .no => .notTriggered
    | .yes => if held r.paymentBasis && held r.paymentRegulatory then .met else .pending
    | _ => .pending

theorem settlementNeedsActualPayment (r : Record) (h : assess .settlement r = .met) :
    r.payment = .yes := by
  cases hp : r.payment <;> simp_all [assess]

example : onward .unknown .yes = false := by decide
example : onward .yes .unknown = false := by decide
example : onward .no .unknown = true := by decide
example : held (resolve true true) = false := by decide

end Duty
