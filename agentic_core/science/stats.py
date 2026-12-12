"""W2316 (merged round G05; P10.18 clauses 1-5) - THE STATISTICS WORKSPACE: declared methods only, assumptions checked
and said, and a meta-analysis engine. Every number here is computed by the library function METHODS names (SciPy;
statsmodels is not installed and is not added: requirements.txt is unchanged, so REML and the statsmodels paths are not
offered), never written by a model.

EVERY RESULT (result()): method, library and version, the inputs' digest, n, the statistic, the p-value where the
method has one, the interval and its level, and each assumption's outcome with what it means when it fails. Inputs are
the person's typed data marked "entered", or effect sizes extracted with their span ("span:<id>"); data whose origin is a
model's draft is refused (nothing is computed on a draft's typed "results"). Data limits: at most MAX_ROWS rows and
MAX_COLS columns; a column named like a participant identifier, or a value shaped like an e-mail address or a phone
number, is refused (MQ17).

VALIDATION: docs/SCIENCE_STATS_VALIDATION.json records closed-form cases (each with its derivation and tolerance) that
the guard reproduces; published worked examples were not read in this round (no outbound access) and are FU-2521's.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import scipy
from scipy import stats as st

MAX_ROWS = 100_000
MAX_COLS = 50
ORIGINS = ("entered",)
SHAPIRO_LIMITS = (3, 5000)
ALPHA = 0.05
LIBRARY = f"scipy {scipy.__version__}"

METHODS: Dict[str, Dict[str, Any]] = {
    "t_one_sample": {"calls": "scipy.stats.ttest_1samp", "assumptions": ["normality"],
                     "on_failure": "the t-test's p-value and interval rest on normality, which the check rejected; "
                                   "a sign or Wilcoxon test does not"},
    "t_paired": {"calls": "scipy.stats.ttest_rel", "assumptions": ["normality of the differences"],
                 "on_failure": "the paired t-test rests on normal differences, which the check rejected"},
    "t_student": {"calls": "scipy.stats.ttest_ind(equal_var=True)", "assumptions": ["normality", "equal variances"],
                  "on_failure": "Student's t assumes equal variances and normality; Welch's t does not assume equal "
                                "variances, and Mann-Whitney neither"},
    "t_welch": {"calls": "scipy.stats.ttest_ind(equal_var=False)", "assumptions": ["normality"],
                "on_failure": "Welch's t rests on normality in each group, which the check rejected"},
    "mann_whitney": {"calls": "scipy.stats.mannwhitneyu", "assumptions": [],
                     "on_failure": "none checked: a rank test; with ties the exact p-value is not used"},
    "chi_square": {"calls": "scipy.stats.chi2_contingency(correction=False)", "assumptions": ["expected counts >= 5"],
                   "on_failure": "an expected count is below 5, so the chi-square approximation is poor; Fisher's "
                                 "exact test is the alternative for a 2x2 table"},
    "fisher_exact": {"calls": "scipy.stats.fisher_exact", "assumptions": [], "on_failure": "none: exact for 2x2"},
    "pearson": {"calls": "scipy.stats.pearsonr", "assumptions": ["normality"],
                "on_failure": "Pearson's test rests on normality; Spearman's rank correlation does not"},
    "spearman": {"calls": "scipy.stats.spearmanr", "assumptions": [], "on_failure": "none checked: a rank method"},
    "linear_regression": {"calls": "scipy.stats.linregress", "assumptions": ["normality of the residuals"],
                          "on_failure": "the slope's interval rests on normal residuals, which the check rejected"},
    "logistic_regression": {"calls": "Newton-Raphson (numpy.linalg.solve) on the binomial log-likelihood; Wald "
                                     "intervals from the inverse information at the optimum, scipy.stats.norm",
                            "assumptions": ["no separation"],
                            "on_failure": "the outcome is perfectly separated by a predictor, so the estimate does "
                                          "not exist; nothing is reported"},
    "proportion_wilson": {"calls": "closed form (Wilson score) with scipy.stats.norm.ppf", "assumptions": [],
                          "on_failure": "none"},
    "power_t_two_sample": {"calls": "scipy.stats.nct (the noncentral t)", "assumptions": ["normality (planned)"],
                           "on_failure": "a planning figure under normality, not a measurement"},
    "power_two_proportions": {"calls": "scipy.stats.norm (the normal approximation)",
                              "assumptions": ["normal approximation"],
                              "on_failure": "a planning figure under the normal approximation"},
    "meta_fixed": {"calls": "inverse-variance weighting (closed form) with scipy.stats.norm",
                   "assumptions": ["a variance for every study"], "on_failure": "refused: a study has no variance"},
    "meta_random_dl": {"calls": "DerSimonian-Laird (closed form) with scipy.stats.norm and scipy.stats.t",
                       "assumptions": ["a variance for every study", "at least 3 studies for a prediction interval"],
                       "on_failure": "refused: a study has no variance; with fewer than 3 studies no prediction "
                                     "interval is given"},
}

_ID_COLUMN = re.compile(r"(?i)^(?:.*\b)?(name|first[ _-]?name|last[ _-]?name|surname|e[ _-]?mail|phone|mobile|address|"
                        r"post[ _-]?code|zip|date[ _-]?of[ _-]?birth|dob|nhs[ _-]?(number|no)|ssn|national[ _-]?id|"
                        r"patient[ _-]?id|participant[ _-]?id|subject[ _-]?id|mrn)(?:\b.*)?$")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"^\+?\d[\d \-()]{8,}\d$")


class Refused(ValueError):
    pass


# ── inputs ────────────────────────────────────────────────────────────────────────────────────────────────────────
def accept(data: Dict[str, Any]) -> Dict[str, Any]:
    """{origin, columns: {name: [values]}} -> the same, checked: its origin, its size, no participant identifier."""
    if not isinstance(data, dict):
        raise Refused("data is {origin, columns}")
    origin = data.get("origin")
    if origin not in ORIGINS and not (isinstance(origin, str) and re.fullmatch(r"span:spn-[0-9a-f]{16}", origin)):
        raise Refused("data is the person's own (origin \"entered\") or extracted from a span (\"span:<id>\"); "
                      "a draft's typed results are not computed on")
    cols = data.get("columns")
    if not isinstance(cols, dict) or not cols:
        raise Refused("data has at least one column")
    if len(cols) > MAX_COLS:
        raise Refused(f"at most {MAX_COLS} columns")
    for name, vals in cols.items():
        if _ID_COLUMN.match(str(name)):
            raise Refused(f"the column \"{name}\" is named like a participant identifier: such data is refused")
        if not isinstance(vals, list) or len(vals) > MAX_ROWS:
            raise Refused(f"a column is a list of at most {MAX_ROWS} values")
        for v in vals:
            if isinstance(v, str) and (_EMAIL.search(v) or _PHONE.match(v.strip())):
                raise Refused(f"the column \"{name}\" holds a value shaped like an e-mail address or a phone number: "
                              f"such data is refused")
    return data


def _nums(vals: Sequence[Any], what: str) -> np.ndarray:
    try:
        a = np.asarray([float(v) for v in vals], dtype=float)
    except (TypeError, ValueError):
        raise Refused(f"{what} holds a value that is not a number") from None
    if not np.all(np.isfinite(a)):
        raise Refused(f"{what} holds a value that is not finite")
    return a


def digest(inputs: Any) -> str:
    return hashlib.sha256(json.dumps(inputs, sort_keys=True, default=str).encode()).hexdigest()


def result(method: str, inputs: Any, n: Any, statistic: Dict[str, Any], *, p_value: Optional[float] = None,
           interval: Optional[Dict[str, Any]] = None, assumptions: Optional[List[Dict[str, Any]]] = None,
           extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """THE ONE RESULT WRITER (a model-path module never imports it: model_path_importers)."""
    if method not in METHODS:
        raise Refused("not a declared method")
    #  review 1 (G05): a figure the method does not define for these data (nan) is refused, never reported
    figures = list((statistic or {}).values()) + [p_value] + [(interval or {}).get(k) for k in ("low", "high")]
    if any(isinstance(v, float) and math.isnan(v) for v in figures):
        raise Refused(f"{method} is not defined for these data (a figure came out as not a number)")
    a = assumptions or []
    failed = [x for x in a if x["outcome"] == "failed"]
    said = [f"{method} by {METHODS[method]['calls']} ({LIBRARY})"]
    if failed:
        said.append("assumption failed: " + "; ".join(x["name"] for x in failed) + " - " + METHODS[method]["on_failure"])
    return {"method": method, "library": LIBRARY, "calls": METHODS[method]["calls"], "inputs_digest": digest(inputs),
            "n": n, "statistic": statistic, "p_value": p_value, "interval": interval, "assumptions": a,
            "said": ". ".join(said), **(extra or {})}


# ── assumptions ───────────────────────────────────────────────────────────────────────────────────────────────────
def normality(x: np.ndarray, name: str = "normality") -> Dict[str, Any]:
    lo, hi = SHAPIRO_LIMITS
    if not lo <= len(x) <= hi:
        return {"name": name, "outcome": "not_checked", "test": "Shapiro-Wilk (scipy.stats.shapiro)",
                "said": f"not checked: Shapiro-Wilk is used for {lo}-{hi} values"}
    if np.ptp(x) == 0:
        return {"name": name, "outcome": "not_checked", "test": "Shapiro-Wilk", "said": "not checked: no variation"}
    w, p = st.shapiro(x)
    return {"name": name, "outcome": "failed" if p < ALPHA else "not_rejected", "test": "Shapiro-Wilk",
            "statistic": float(w), "p_value": float(p),
            "said": (f"rejected at {ALPHA} (p = {p:.3g})" if p < ALPHA else
                     f"not rejected at {ALPHA} (p = {p:.3g}); with few values this test has little power")}


def equal_variances(a: np.ndarray, b: np.ndarray) -> Dict[str, Any]:
    s, p = st.levene(a, b)
    return {"name": "equal variances", "outcome": "failed" if p < ALPHA else "not_rejected",
            "test": "Levene (scipy.stats.levene)", "statistic": float(s), "p_value": float(p),
            "said": f"{'rejected' if p < ALPHA else 'not rejected'} at {ALPHA} (p = {p:.3g})"}


def _no_variation(se: float) -> None:
    """Review 1 (G05): with no variation the standard error is 0, and a t-test would say p = 0 and an interval of
    width 0; that is more certainty than the data hold, so it is refused."""
    if not (math.isfinite(se) and se > 0):
        raise Refused("the data have no variation, so a t-test is not defined for them")


def _t_interval(mean: float, se: float, df: float, level: float = 0.95) -> Dict[str, Any]:
    q = st.t.ppf(0.5 + level / 2, df)
    return {"low": mean - q * se, "high": mean + q * se, "level": level, "of": "the mean difference"}


# ── the methods ───────────────────────────────────────────────────────────────────────────────────────────────────
def t_one_sample(x: Sequence[Any], mu0: float = 0.0) -> Dict[str, Any]:
    a = _nums(x, "the sample")
    if len(a) < 2:
        raise Refused("at least 2 values")
    se = a.std(ddof=1) / math.sqrt(len(a))
    _no_variation(se)
    r = st.ttest_1samp(a, mu0)
    return result("t_one_sample", {"x": list(a), "mu0": mu0}, len(a), {"t": float(r.statistic), "df": len(a) - 1},
                  p_value=float(r.pvalue), interval={**_t_interval(a.mean() - mu0, se, len(a) - 1),
                                                     "of": "the mean minus mu0"},
                  assumptions=[normality(a)])


def t_paired(x: Sequence[Any], y: Sequence[Any]) -> Dict[str, Any]:
    a, b = _nums(x, "x"), _nums(y, "y")
    if len(a) != len(b) or len(a) < 2:
        raise Refused("paired samples of equal length, at least 2")
    d = a - b
    _no_variation(d.std(ddof=1) / math.sqrt(len(d)))
    r = st.ttest_rel(a, b)
    return result("t_paired", {"x": list(a), "y": list(b)}, len(a), {"t": float(r.statistic), "df": len(a) - 1},
                  p_value=float(r.pvalue), interval=_t_interval(d.mean(), d.std(ddof=1) / math.sqrt(len(d)), len(d) - 1),
                  assumptions=[normality(d, "normality of the differences")])


def t_two_sample(x: Sequence[Any], y: Sequence[Any], welch: bool = True) -> Dict[str, Any]:
    a, b = _nums(x, "x"), _nums(y, "y")
    if len(a) < 2 or len(b) < 2:
        raise Refused("at least 2 values in each group")
    va, vb, na, nb = a.var(ddof=1), b.var(ddof=1), len(a), len(b)
    _no_variation(math.sqrt(va / na + vb / nb))
    r = st.ttest_ind(a, b, equal_var=not welch)
    if welch:
        se = math.sqrt(va / na + vb / nb)
        df = (va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
        checks = [normality(a, "normality (x)"), normality(b, "normality (y)")]
    else:
        sp = ((na - 1) * va + (nb - 1) * vb) / (na + nb - 2)
        se, df = math.sqrt(sp * (1 / na + 1 / nb)), na + nb - 2
        checks = [normality(a, "normality (x)"), normality(b, "normality (y)"), equal_variances(a, b)]
    return result("t_welch" if welch else "t_student", {"x": list(a), "y": list(b)}, [na, nb],
                  {"t": float(r.statistic), "df": float(df)}, p_value=float(r.pvalue),
                  interval=_t_interval(a.mean() - b.mean(), se, df), assumptions=checks)


def mann_whitney(x: Sequence[Any], y: Sequence[Any]) -> Dict[str, Any]:
    a, b = _nums(x, "x"), _nums(y, "y")
    if not len(a) or not len(b):
        raise Refused("at least 1 value in each group")
    r = st.mannwhitneyu(a, b, alternative="two-sided", method="auto")
    return result("mann_whitney", {"x": list(a), "y": list(b)}, [len(a), len(b)], {"U": float(r.statistic)},
                  p_value=float(r.pvalue))


def _table(t: Any) -> np.ndarray:
    a = np.asarray(t, dtype=float)
    if a.ndim != 2 or a.shape[0] < 2 or a.shape[1] < 2 or np.any(a < 0) or np.any(a != np.round(a)):
        raise Refused("a contingency table of counts, at least 2x2")
    return a


def chi_square(table: Any) -> Dict[str, Any]:
    a = _table(table)
    if np.any(a.sum(axis=0) == 0) or np.any(a.sum(axis=1) == 0):
        raise Refused("a row or a column of the table is all zero, so no expected count can be formed")
    chi2, p, dof, exp = st.chi2_contingency(a, correction=False)
    low = float(exp.min())
    chk = {"name": "expected counts >= 5", "outcome": "failed" if low < 5 else "met",
           "said": f"the smallest expected count is {low:.3g}"}
    return result("chi_square", {"table": a.tolist()}, int(a.sum()), {"chi2": float(chi2), "df": int(dof)},
                  p_value=float(p), assumptions=[chk])


def fisher_exact(table: Any) -> Dict[str, Any]:
    a = _table(table)
    if a.shape != (2, 2):
        raise Refused("Fisher's exact test here is for a 2x2 table")
    odds, p = st.fisher_exact(a)
    return result("fisher_exact", {"table": a.tolist()}, int(a.sum()), {"odds_ratio": float(odds)}, p_value=float(p))


def correlation(x: Sequence[Any], y: Sequence[Any], kind: str = "pearson") -> Dict[str, Any]:
    a, b = _nums(x, "x"), _nums(y, "y")
    if len(a) != len(b) or len(a) < 3:
        raise Refused("paired values, at least 3")
    if kind == "pearson":
        r = st.pearsonr(a, b)
        ci = r.confidence_interval(0.95)
        return result("pearson", {"x": list(a), "y": list(b)}, len(a), {"r": float(r.statistic)},
                      p_value=float(r.pvalue), interval={"low": float(ci.low), "high": float(ci.high), "level": 0.95,
                                                         "of": "r (Fisher's z)"},
                      assumptions=[normality(a, "normality (x)"), normality(b, "normality (y)")])
    if kind == "spearman":
        r = st.spearmanr(a, b)
        return result("spearman", {"x": list(a), "y": list(b)}, len(a), {"rho": float(r.statistic)},
                      p_value=float(r.pvalue))
    raise Refused("pearson or spearman")


def linear_regression(x: Sequence[Any], y: Sequence[Any]) -> Dict[str, Any]:
    a, b = _nums(x, "x"), _nums(y, "y")
    if len(a) != len(b) or len(a) < 3:
        raise Refused("paired values, at least 3")
    if np.ptp(a) == 0:                                  # review 2 (G05): scipy raises a bare ValueError here
        raise Refused("x has no variation, so no line can be fitted")
    r = st.linregress(a, b)
    #  review 2 (G05): points exactly on a line leave no residual variation; scipy then says a standard error of 0 and a
    #  p-value of its own choosing (1e-20), more certainty than the data hold, so it is refused (as _no_variation)
    if not (math.isfinite(float(r.stderr)) and float(r.stderr) > 0):
        raise Refused("the points lie exactly on a line (no residual variation), so the slope's interval and p-value "
                      "are not defined")
    resid = b - (r.intercept + r.slope * a)
    return result("linear_regression", {"x": list(a), "y": list(b)}, len(a),
                  {"slope": float(r.slope), "intercept": float(r.intercept), "r": float(r.rvalue),
                   "slope_se": float(r.stderr), "intercept_se": float(r.intercept_stderr)},
                  p_value=float(r.pvalue), interval={**_t_interval(r.slope, r.stderr, len(a) - 2), "of": "the slope"},
                  assumptions=[normality(resid, "normality of the residuals")])


def logistic_regression(x: Sequence[Any], y: Sequence[Any]) -> Dict[str, Any]:
    """One predictor: logit P(y=1) = b0 + b1 x, by maximum likelihood."""
    a, b = _nums(x, "x"), _nums(y, "y")
    if len(a) != len(b) or not set(np.unique(b)) <= {0.0, 1.0}:
        raise Refused("y is 0 or 1 for each x")
    #  separation: one side of a threshold holds only one outcome
    xs1, xs0 = a[b == 1], a[b == 0]
    if not len(xs1) or not len(xs0) or xs1.min() >= xs0.max() or xs0.min() >= xs1.max():
        chk = {"name": "no separation", "outcome": "failed", "said": "the outcome is separated by x"}
        return result("logistic_regression", {"x": list(a), "y": list(b)}, len(a), {}, assumptions=[chk],
                      extra={"refused": "no estimate exists under separation"})
    X = np.column_stack([np.ones_like(a), a])

    beta, converged, steps = np.zeros(2), False, 0
    try:
        with np.errstate(over="ignore"):
            for steps in range(1, 101):                # Newton-Raphson on the log-likelihood (IRLS)
                pr = 1 / (1 + np.exp(-(X @ beta)))
                step = np.linalg.solve(X.T @ (X * (pr * (1 - pr))[:, None]), X.T @ (b - pr))
                beta = beta + step
                if not np.all(np.isfinite(beta)):
                    break
                if float(np.max(np.abs(step))) < 1e-12:
                    converged = True
                    break
    except np.linalg.LinAlgError:
        converged = False
    #  review 1 (G05): an estimate Newton-Raphson did not reach is not reported (no p-value, no interval)
    if not converged:
        chk = {"name": "the fit converged", "outcome": "failed",
               "said": f"Newton-Raphson did not converge in {steps} steps"}
        return result("logistic_regression", {"x": list(a), "y": list(b)}, len(a), {}, assumptions=[chk],
                      extra={"refused": "no estimate is reported: the fit did not converge"})

    class fit:                                         # noqa: N801 - the fit's two fields, read below
        x, success = beta, converged
    p = 1 / (1 + np.exp(-(X @ fit.x)))
    info = X.T @ (X * (p * (1 - p))[:, None])
    se = np.sqrt(np.diag(np.linalg.inv(info)))
    z = st.norm.ppf(0.975)
    return result("logistic_regression", {"x": list(a), "y": list(b)}, len(a),
                  {"intercept": float(fit.x[0]), "slope": float(fit.x[1]), "slope_se": float(se[1]),
                   "intercept_se": float(se[0]), "converged": bool(fit.success)},
                  p_value=float(2 * st.norm.sf(abs(fit.x[1] / se[1]))),
                  interval={"low": float(fit.x[1] - z * se[1]), "high": float(fit.x[1] + z * se[1]), "level": 0.95,
                            "of": "the slope (log odds ratio per unit of x), Wald"},
                  assumptions=[{"name": "no separation", "outcome": "met", "said": "the outcome is not separated"}])


def proportion(k: int, n: int, level: float = 0.95) -> Dict[str, Any]:
    if not (isinstance(k, int) and isinstance(n, int)) or n <= 0 or not 0 <= k <= n:
        raise Refused("0 <= k <= n, n > 0, whole numbers")
    if not (isinstance(level, (int, float)) and 0 < level < 1):
        raise Refused("the level is between 0 and 1")
    z = st.norm.ppf(0.5 + level / 2)
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return result("proportion_wilson", {"k": k, "n": n}, n, {"proportion": p},
                  interval={"low": max(0.0, mid - half), "high": min(1.0, mid + half), "level": level,
                            "of": "the proportion (Wilson score)"})


def power_t_two_sample(d: float, n_per_group: int, alpha: float = ALPHA) -> Dict[str, Any]:
    """Two-sided, equal groups, effect size d (Cohen's), by the noncentral t."""
    if not isinstance(n_per_group, int) or n_per_group < 2:
        raise Refused("at least 2 per group, a whole number")
    if not (0 < alpha < 1) or not math.isfinite(d):
        raise Refused("0 < alpha < 1 and a finite effect size")
    df = 2 * n_per_group - 2
    nc = d * math.sqrt(n_per_group / 2)
    q = st.t.ppf(1 - alpha / 2, df)
    power = float(st.nct.sf(q, df, nc) + st.nct.cdf(-q, df, nc))
    return result("power_t_two_sample", {"d": d, "n": n_per_group, "alpha": alpha}, 2 * n_per_group,
                  {"power": power, "df": df, "noncentrality": nc})


def power_two_proportions(p1: float, p2: float, n_per_group: int, alpha: float = ALPHA) -> Dict[str, Any]:
    if not (0 < p1 < 1 and 0 < p2 < 1) or not isinstance(n_per_group, int) or n_per_group < 1 or not 0 < alpha < 1:
        raise Refused("0 < p1, p2 < 1, n >= 1 (a whole number) and 0 < alpha < 1")
    pbar = (p1 + p2) / 2
    se0 = math.sqrt(2 * pbar * (1 - pbar) / n_per_group)
    se1 = math.sqrt(p1 * (1 - p1) / n_per_group + p2 * (1 - p2) / n_per_group)
    z = st.norm.ppf(1 - alpha / 2)
    diff = abs(p1 - p2)
    power = float(st.norm.cdf((diff - z * se0) / se1) + st.norm.cdf((-diff - z * se0) / se1))
    return result("power_two_proportions", {"p1": p1, "p2": p2, "n": n_per_group, "alpha": alpha}, 2 * n_per_group,
                  {"power": power})


# ── meta-analysis ─────────────────────────────────────────────────────────────────────────────────────────────────
def _studies(studies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not isinstance(studies, list) or len(studies) < 2:
        raise Refused("a meta-analysis needs at least 2 studies")
    out = []
    for i, s in enumerate(studies):
        if not isinstance(s, dict):
            raise Refused(f"study {i + 1} is not an object")
        origin = s.get("origin")
        if origin != "entered" and not (isinstance(origin, str) and re.fullmatch(r"span:spn-[0-9a-f]{16}", origin)):
            raise Refused(f"study {i + 1}: an effect is extracted with its span (\"span:<id>\") or typed by the person "
                          f"(\"entered\")")
        var = s.get("variance")
        if var is None and s.get("se") is not None:
            var = float(s["se"]) ** 2
        if var is None:
            raise Refused(f"study {i + 1} has no variance or standard error: the meta-analysis is refused")
        try:                                           # review 1 (G05): a missing or non-numeric effect is refused
            var, eff = float(var), float(s.get("effect"))
        except (TypeError, ValueError):
            raise Refused(f"study {i + 1}: its effect and a positive variance are numbers") from None
        if not math.isfinite(var) or var <= 0 or not math.isfinite(eff):
            raise Refused(f"study {i + 1}: its effect and a positive variance are needed")
        out.append({"label": str(s.get("label") or f"study {i + 1}"), "effect": float(s["effect"]), "variance": var,
                    "origin": origin})
    return out


def meta_analysis(studies: List[Dict[str, Any]], model: str = "random_dl", level: float = 0.95) -> Dict[str, Any]:
    """Fixed effect (inverse variance) or random effects (DerSimonian-Laird): the pooled effect and interval, Q,
    I-squared, tau-squared, a prediction interval (random effects, 3+ studies) and the forest table."""
    ss = _studies(studies)
    if not (isinstance(level, (int, float)) and 0 < level < 1):
        raise Refused("the level is between 0 and 1")
    y = np.array([s["effect"] for s in ss])
    v = np.array([s["variance"] for s in ss])
    w = 1 / v
    fe = float(np.sum(w * y) / np.sum(w))
    q = float(np.sum(w * (y - fe) ** 2))
    k = len(ss)
    df = k - 1
    c = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
    tau2 = max(0.0, (q - df) / c) if c > 0 else 0.0
    i2 = max(0.0, (q - df) / q) if q > 0 else 0.0
    z = st.norm.ppf(0.5 + level / 2)
    if model == "fixed":
        est, var_est, weights, tau2_used = fe, float(1 / np.sum(w)), w, 0.0
        method = "meta_fixed"
    elif model == "random_dl":
        wr = 1 / (v + tau2)
        est, var_est, weights, tau2_used = float(np.sum(wr * y) / np.sum(wr)), float(1 / np.sum(wr)), wr, tau2
        method = "meta_random_dl"
    else:
        raise Refused("fixed or random_dl (REML needs statsmodels, which is not installed)")
    se = math.sqrt(var_est)
    pi = None
    if method == "meta_random_dl" and k >= 3:
        tq = st.t.ppf(0.5 + level / 2, k - 2)
        half = tq * math.sqrt(tau2_used + var_est)
        pi = {"low": est - half, "high": est + half, "level": level, "of": "a new study's effect (t, k-2 df)"}
    forest = [{"label": s["label"], "effect": s["effect"], "low": s["effect"] - z * math.sqrt(s["variance"]),
               "high": s["effect"] + z * math.sqrt(s["variance"]), "weight": float(wt / np.sum(weights)),
               "origin": s["origin"]} for s, wt in zip(ss, weights)]
    return result(method, ss, k, {"pooled": est, "se": se, "Q": q, "df": df, "I2": i2, "tau2": tau2_used},
                  p_value=float(2 * st.norm.sf(abs(est / se))),
                  interval={"low": est - z * se, "high": est + z * se, "level": level, "of": "the pooled effect"},
                  assumptions=[{"name": "a variance for every study", "outcome": "met", "said": "each study has one"}],
                  extra={"prediction_interval": pi, "forest": forest,
                         "prediction_interval_said": None if pi else
                         ("not given: fewer than 3 studies" if method == "meta_random_dl" else
                          "not given for a fixed-effect model")})


# ── the census: no model path imports the result writer ───────────────────────────────────────────────────────────
def model_path_importers(root=None) -> List[str]:
    """Every module under agentic_core that reaches a model AND imports this module (by any name), or names result."""
    import pathlib
    from agentic_core.science import evidence as ev
    root = pathlib.Path(root) if root else pathlib.Path(__file__).resolve().parents[1]
    base = root.parent
    found = []
    for here, f, tree in ev._parsed(root):
        if here == "agentic_core.science.stats":
            continue
        imps = [(m, full) for m, full, _b in ev._imported(tree, here)]
        hits = [full for m, full in imps if m == "agentic_core.science.stats" or full == "agentic_core.science.stats"
                or full.startswith("agentic_core.science.stats.")]
        if hits and ev._direct_model(tree, here):
            found.append(f"{f.relative_to(base).as_posix()}: {hits[0]} beside {ev._direct_model(tree, here)[0]}")
    return found
