"""Finite handoff checks. Only ranks and booleans enter a Lean certificate."""
from graphlib import CycleError, TopologicalSorter

from tools.decision import need


_FIELDS = ("done", "known", "verified", "fresh")


def _key(value):
    need(type(value) is str and value and value.strip() == value and value.isprintable(),
         "invalid task identifier")
    return value


def _ids(seq, label):
    need(isinstance(seq, (list, tuple)), "expected a list of " + label)
    ids = {_key(key) for key in seq}
    need(len(ids) == len(seq), "duplicate " + label)
    return ids


def _rank(expected, edges):
    """Rank all tasks, including isolated ones. Links point to prerequisites."""
    need(isinstance(edges, (list, tuple)), "expected a list of dependencies")
    upstream = {key: set() for key in expected}
    for edge in edges:
        need(isinstance(edge, (list, tuple)) and len(edge) == 2, "invalid dependency")
        dependent, prerequisite = map(_key, edge)
        need(dependent in upstream and prerequisite in upstream, "dependency outside scope")
        need(prerequisite not in upstream[dependent], "duplicate dependency")
        upstream[dependent].add(prerequisite)
    graph = TopologicalSorter()
    for key in expected:
        graph.add(key)
    for key in expected:
        graph.add(key, *sorted(upstream[key]))
    try:
        return list(graph.static_order()), upstream
    except CycleError as exc:
        raise ValueError("cyclic dependency") from exc


def _bool(value):
    return "true" if value else "false"


def assess(expected, rows, changed=(), edges=(), positive=True):
    """Return process status and decide propositions, never authorization.

    Missing and unexpected submissions block writing. Malformed data or a
    structurally invalid plan raise ValueError before any certificate is built.
    Read JSON with decision.read to reject duplicate object keys at the boundary.
    """
    required = _ids(expected, "expected task")
    need(required, "empty task manifest")
    need(type(positive) is bool, "positive must be a boolean")
    need(isinstance(rows, dict), "expected a task register")
    for key, row in rows.items():
        _key(key)
        need(isinstance(row, dict) and set(row) == set(_FIELDS), "invalid task fields")
        need(all(type(row[name]) is bool for name in _FIELDS), "invalid task flag")
    revised = _ids(changed, "changed task")
    need(revised <= required, "change outside scope")
    order, upstream = _rank(expected, edges)
    affected = set(revised)
    for key in order:
        if not affected.isdisjoint(upstream[key]):
            affected.add(key)

    extra = sorted(set(rows) - required)
    writing = not extra
    current = True
    supported = True
    blockers = []
    for key in expected:
        if key not in rows:
            writing = False
            blockers.append([key, "missing"])
            continue
        row = rows[key]
        if not row["done"]:
            writing = False
            blockers.append([key, "unfinished"])
        if key in affected and not row["fresh"]:
            current = False
            blockers.append([key, "stale"])
        if not row["known"] or not row["verified"]:
            supported = False
            if positive:
                blockers.append([key, "unknown" if not row["known"] else "unverified"])
    blockers.extend([key, "unexpected"] for key in extra)
    positive_ready = writing and current and supported
    ready = positive_ready if positive else writing and current
    report = dict(writing_complete=writing, ready=ready, positive_ready=positive_ready,
                  affected=[key for key in expected if key in affected],
                  blockers=blockers, legal_approval=False)

    # A canonical order makes coverage exact. Extra rows get distinct ranks.
    ranks = {key: i for i, key in enumerate(order + extra, 1)}
    manifest = str([ranks[key] for key in order])
    encoded = []
    for key in sorted(rows, key=ranks.__getitem__):
        flags = [_bool(rows[key][field]) for field in _FIELDS]
        encoded.append("⟨" + ",".join([str(ranks[key]), *flags]) + "⟩")
    tasks = "[" + ",".join(encoded) + "]"
    seeds = str(sorted(ranks[k] for k in revised))
    result = str(sorted(ranks[k] for k in affected))
    links = str(sorted((ranks[k], ranks[p]) for k in order for p in upstream[k]))

    def check(expr, value):
        return "example : Guard." + expr + " = " + _bool(value) + " := by decide"

    inputs = f"{manifest} {tasks} {seeds} {result} {links}"
    lean = [
        check(f"writing {manifest} {tasks}", writing),
        check(f"impact {manifest} {seeds} {result} {links}", True),
        check(f"current {result} {tasks}", current),
        check(f"evidence {tasks}", all(r["known"] and r["verified"] for r in rows.values())),
        check(f"ready {inputs} true", positive_ready),
        check(f"legalApproval {_bool(ready)}", False),
    ]
    if not positive:
        lean.append(check(f"ready {inputs} false", ready))
    return report, lean
