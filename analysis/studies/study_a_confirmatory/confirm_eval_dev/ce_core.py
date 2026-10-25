"""DEVELOPMENT-ONLY / CONFIRMATORY EVALUATION CORE (synthetic-only stage) - NOT FINAL EVIDENCE.
Standard library only. Implements the D02 analysis definition and the D01 cap rule:
  exact AUC from integer counts; exact linear-interpolated percentiles; exact V1-V6 classification against 0 and
  delta; round-half-to-even display that never conceals a boundary relationship; D02 statement wording; min_cap."""
import math
from decimal import Decimal, getcontext
from fractions import Fraction

DELTA = Fraction(1, 20)          # D02 (passed explicitly by callers; this constant is used only for the wording)
COVERAGE_CAVEAT = ("The interval is a 95 % percentile cluster-bootstrap interval, conditional on resamples that contain "
                   "both classes. With ten seed clusters, its nominal coverage is not established.")
SECONDARY_NOTE = "Secondary results are descriptive and do not modify the primary verdict."
ESTIMAND = "conditional discrimination on the pairs both methods judge"


def exact_auc(rD, rH, mD, mH):
    """Weighted Mann-Whitney AUC, ties 1/2, as an exact Fraction from INTEGER weights.
    N = sum_i mD_i * (2 * below_i + equal_i); AUC = N / (2 * sD * sH). Returns None if sD == 0 or sH == 0."""
    sD, sH = sum(mD), sum(mH)
    if not all(type(w) is int and w >= 0 for w in list(mD) + list(mH)):
        raise ValueError("weights must be non-negative Python ints")
    if sD == 0 or sH == 0:
        return None
    N = 0
    for ri, wi in zip(rD, mD):
        if wi:
            below = sum(wj for rj, wj in zip(rH, mH) if rj < ri)
            equal = sum(wj for rj, wj in zip(rH, mH) if rj == ri)
            N += wi * (2 * below + equal)
    return Fraction(N, 2 * sD * sH)


def percentile_index(B, q):
    """numpy 'linear' virtual index h = (B - 1) * q / 100 as an exact Fraction; q given as a Fraction."""
    if not (type(B) is int and B >= 2) or not isinstance(q, Fraction) or not (0 <= q <= 100):
        raise ValueError("B must be an int >= 2 and q a Fraction in [0, 100]")
    return Fraction(B - 1) * q / 100


def exact_percentile(sorted_vals, q):
    """Exact linear interpolation on an exactly sorted list of Fractions (0-based order statistics)."""
    B = len(sorted_vals)
    h = percentile_index(B, q)
    lo = h.numerator // h.denominator
    frac = h - lo
    x = sorted_vals
    return x[lo] if frac == 0 else x[lo] + frac * (x[lo + 1] - x[lo])


Q_LO, Q_HI = Fraction(5, 2), Fraction(195, 2)


def classify(L, U, delta):
    """D02 V1-V6; exact comparisons; requires L <= U (Fractions)."""
    if not all(isinstance(v, Fraction) for v in (L, U, delta)):
        raise ValueError("L, U and delta must be Fractions (exact classification)")
    if L > U:
        raise ValueError("L > U")
    if L >= delta:
        return "V1"
    if L > 0:
        return "V2" if U >= delta else "V3"
    if U >= delta:
        return "V4"
    return "V5" if U > 0 else "V6"


def _rel(a, b):
    return (a > b) - (a < b)


def display(v, delta):
    """Round-half-to-even to the smallest k >= 3 decimals preserving the relation of v to 0 and to delta.
    Exact equality is marked. Returns (text, k)."""
    if not isinstance(v, Fraction):
        raise ValueError("display needs the exact Fraction")
    suffix = " (= δ exactly)" if v == delta else (" (= 0 exactly)" if v == 0 else "")
    k = 3
    while True:
        r = Fraction(round(v * 10 ** k), 10 ** k)                      # Fraction.__round__ is round-half-to-even
        if (v == 0 or v == delta) or (_rel(r, 0) == _rel(v, 0) and _rel(r, delta) == _rel(v, delta)):
            break
        k += 1
    n = round(v * 10 ** k)
    s = "-" if n < 0 else ""
    n = abs(n)
    txt = f"{s}{n // 10 ** k}.{n % 10 ** k:0{k}d}"
    assert txt not in ("-0." + "0" * k,), "negative zero displayed"
    return txt + suffix, k


STATEMENTS = {
    "V1": "Meaningful improvement shown: O1 improves {E} over B-PIPE by at least δ = 0.05 (ΔAUC = {d}, 95 % interval [{L}, {U}]).",
    "V2": "Positive improvement shown; meaningfulness unresolved: O1 improves {E} over B-PIPE (ΔAUC = {d}, 95 % interval [{L}, {U}]), but the data neither show nor rule out an improvement of at least δ = 0.05.",
    "V3": "Positive improvement shown, below the meaningful threshold: O1 improves {E} over B-PIPE (ΔAUC = {d}, 95 % interval [{L}, {U}]), but an improvement of at least δ = 0.05 is ruled out.",
    "V4": "INCONCLUSIVE: the data neither show a positive improvement nor rule out an improvement of at least δ = 0.05 of O1 over B-PIPE in {E} (ΔAUC = {d}, 95 % interval [{L}, {U}]). This is not evidence of no difference.",
    "V5": "Meaningful improvement ruled out: an improvement of at least δ = 0.05 of O1 over B-PIPE in {E} is ruled out (95 % interval [{L}, {U}]). A smaller positive effect is neither shown nor excluded.",
    "V6": "No positive improvement: the 95 % interval for O1 minus B-PIPE in {E} lies at or below zero ([{L}, {U}]).",
    "NOT_ESTIMABLE_A": "NOT ESTIMABLE WITH THIS DESIGN: the probability that a bootstrap resample lacks droppers or honest nodes (P = {P}) exceeds the predeclared limit ε = 0.005. The primary comparison is not evaluated. This is a limitation of the design, not a finding about either method.",
    "NOT_ESTIMABLE_B": "NOT ESTIMABLE WITH THIS DESIGN: the common judged set contains no {cls} pairs. The primary comparison is not evaluated. This is a limitation of the design, not a finding about either method.",
    "PIPELINE_ANOMALY": "PIPELINE ANOMALY: the analysis stopped at {stage} because {check}. No research result is reported. The evidence has been preserved for investigation.",
}


def min_cap(eps, gamma, B):
    """Smallest N with Pr(Bin(N, eps) >= N - B + 1) <= gamma (D01). eps: Fraction; gamma: decimal string.
    Search with a log-gamma tail, then confirm N and N - 1 with a 60-digit Decimal recurrence from an exact first term."""
    if not isinstance(eps, Fraction) or not (0 < eps < 1) or not (type(B) is int and B > 0):
        raise ValueError("eps must be a Fraction in (0, 1); B a positive int")
    g = Decimal(gamma)
    if not (0 < g < 1):
        raise ValueError("gamma must be in (0, 1)")
    p = float(eps)

    def tail_float(N):
        m = N - B + 1
        lp, lq = math.log(p), math.log1p(-p)
        t = [math.lgamma(N + 1) - math.lgamma(k + 1) - math.lgamma(N - k + 1) + k * lp + (N - k) * lq for k in range(m, N + 1)]
        mx = max(t)
        return math.exp(mx) * sum(math.exp(x - mx) for x in t)

    def tail_exact(N):
        getcontext().prec = 60
        m = N - B + 1
        a, b = eps.numerator, eps.denominator
        first = Fraction(math.comb(N, m) * a ** m * (b - a) ** (N - m), b ** N)
        t, s, k = Decimal(first.numerator) / Decimal(first.denominator), Decimal(0), m
        ra = Decimal(a) / Decimal(b - a)
        while True:
            s += t
            if k >= N:
                return s
            r = Decimal(N - k) / Decimal(k + 1) * ra
            if r < 1 and t * r / (1 - r) < s * Decimal("1e-40"):
                return s + t * r / (1 - r)                              # conservative: add the remainder bound
            t *= r; k += 1

    N = B
    while tail_float(N) > float(g):
        N += 1
    while tail_exact(N) > g:                                            # exact confirmation (may move up)
        N += 1
    while N > B and tail_exact(N - 1) <= g:                             # minimality (may move down)
        N -= 1
    return N
