import Init
import Claim
namespace Grounds

def alternatives : List Docket.Truth → Docket.Truth
  | [] => .no
  | p :: ps => Docket.eitherPath p (alternatives ps)

-- Both lists contain sorted, unique identifiers supplied by the host.
def covered (expected examined : List Nat) (attested : Bool) : Bool :=
  attested && !examined.isEmpty && decide (expected = examined)

def conclude : Docket.Truth → Bool → Docket.Truth
  | .no, false => .unknown
  | r, _ => r

theorem negativeNeedsCoverage (r : Docket.Truth) (ok : Bool)
    (h : conclude r ok = .no) : r = .no ∧ ok = true := by
  cases r <;> cases ok <;> simp_all [conclude]

theorem unequalManifestBlocksDenial (xs ys : List Nat) (b : Bool) (h : xs ≠ ys) :
    conclude .no (covered xs ys b) = .unknown := by
  simp [covered, h, conclude]

theorem independentSufficientGround (xs : List Docket.Truth) (b : Bool) :
    conclude (alternatives (.yes :: xs)) b = .yes := by
  change conclude (Docket.eitherPath .yes (alternatives xs)) b = .yes
  cases alternatives xs <;> cases b <;> rfl

example : conclude (alternatives [.no]) (covered [1,2] [1] true) = .unknown := by decide
example : conclude (alternatives [.no,.no]) (covered [1,2] [1,2] true) = .no := by decide
example : conclude (alternatives [.no,.yes]) false = .yes := by decide

end Grounds
