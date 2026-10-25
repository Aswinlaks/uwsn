"""DEVELOPMENT-ONLY / PRECHECK CORE (synthetic-only stage, 2026-10-15) - NOT FINAL EVIDENCE.
Pure functions, standard library only, no file or data access.

Contract (memo V3 §4.1): for the full predeclared seed list S (G = |S|) and, for each seed s, the node universe
U_s = distinct X in the H u D pairs of the evaluated set (built exactly as paired_bootstrap builds U), with each node
D or H:
    n_s = |U_s|, d_s = #D, h_s = n_s - d_s
    n_s >= 1: a_s = (h_s/n_s)^n_s, b_s = (d_s/n_s)^n_s, c_s = 0;   n_s = 0: a_s = b_s = c_s = 1
    P(undefined) = abar^G + bbar^G - cbar^G   (unweighted means over S), in exact rational arithmetic.
P is the ideal-uniform model probability that one E2-8 replicate has zero D weight or zero H weight. It is not the
realised undefined count, gives no coverage guarantee and ignores near-degenerate replicates."""
from fractions import Fraction


class PrecheckInputError(ValueError):
    pass


def node_universe(S, H, D):
    """S: list of seed ids (full predeclared list, may include seeds with no pairs). H, D: lists of pair keys
    (seed, o, x). Returns U {s: sorted distinct x} (identical to paired_bootstrap's construction) and cls {(s, x): 'D'|'H'}."""
    if not S:
        raise PrecheckInputError("empty seed list")
    if len(set(S)) != len(S):
        raise PrecheckInputError("duplicate seed ids in S")
    Sset = set(S)
    cls = {}
    for label, pairs in (("H", H), ("D", D)):
        for k in pairs:
            if len(k) != 3:
                raise PrecheckInputError(f"pair key {k!r} is not (seed, o, x)")
            s, _, x = k
            if s not in Sset:
                raise PrecheckInputError(f"pair seed {s!r} not in S")
            if cls.setdefault((s, x), label) != label:
                raise PrecheckInputError(f"node {(s, x)!r} appears in both H and D")
    U = {s: sorted({k[2] for k in H + D if k[0] == s}) for s in S}
    return U, cls


def design_counts(S, U, cls):
    """[(n_s, d_s)] in the order of S, empty seeds included."""
    out = []
    for s in S:
        nodes = U.get(s, [])
        d = sum(1 for x in nodes if cls[(s, x)] == "D")
        out.append((len(nodes), d))
    return out


def undefined_probability(counts):
    """counts: [(n_s, d_s)] over the full seed list. Returns (P, abar, bbar, cbar) as Fractions."""
    if not counts:
        raise PrecheckInputError("empty design")
    G = len(counts)
    a = b = c = Fraction(0)
    for nd in counts:
        if not (isinstance(nd, tuple) and len(nd) == 2 and all(type(v) is int for v in nd)):
            raise PrecheckInputError(f"counts entry {nd!r} is not an (int, int) pair")
        n, d = nd
        if n < 0 or d < 0 or d > n:
            raise PrecheckInputError(f"invalid counts (n={n}, d={d})")
        if n == 0:
            a += 1; b += 1; c += 1
        else:
            a += Fraction(n - d, n) ** n
            b += Fraction(d, n) ** n
    a, b, c = a / G, b / G, c / G
    P = a ** G + b ** G - c ** G
    assert 0 < P <= 1, f"P out of (0, 1]: {P}"          # P = 0 is impossible for a valid design: a bug if reached
    return P, a, b, c


def decide(P, eps):
    """Exact comparison. eps: None (-> PENDING), a Fraction, or a decimal string (e.g. '0.01'); floats are rejected
    to avoid binary rounding at the boundary. P <= eps -> ESTIMABLE; P > eps -> NOT_ESTIMABLE."""
    if eps is None:
        return "PENDING"
    if isinstance(eps, float):
        raise PrecheckInputError("eps must be a Fraction or decimal string, not a float")
    e = Fraction(eps) if isinstance(eps, str) else eps
    if not isinstance(e, Fraction) or not (0 <= e < 1):
        raise PrecheckInputError(f"eps must be in [0, 1): {eps!r}")
    return "ESTIMABLE" if P <= e else "NOT_ESTIMABLE"
