from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
import math

import numpy as np
from scipy.optimize import linprog

from .uncertainty import Axis, IntervalUncertainty, finite_array, reject_masked_values


@dataclass(frozen=True)
class SVDDiagnostics:
    rank: int
    rows: int
    cols: int
    nullity: int
    singular_values: np.ndarray
    condition_nonzero: float
    tolerance: float


def svd_diagnostics(J: np.ndarray, rtol: float | None = None) -> SVDDiagnostics:
    J = np.asarray(J, dtype=float)
    s = np.linalg.svd(J, compute_uv=False)
    tol = (max(J.shape) * np.finfo(float).eps * s[0]) if rtol is None else rtol * s[0]
    rank = int(np.sum(s > tol))
    cond = float(s[0] / s[rank - 1]) if rank else float("inf")
    return SVDDiagnostics(rank, J.shape[0], J.shape[1], J.shape[1] - rank, s, cond, tol)


def pseudoinverse_solution(J: np.ndarray, dy: np.ndarray) -> dict:
    """Return min-norm linearized solution, explicitly retaining non-identifiability."""
    J = np.asarray(J, dtype=float)
    dy = np.asarray(dy, dtype=float)
    diag = svd_diagnostics(J)
    U, s, Vt = np.linalg.svd(J, full_matrices=True)
    pinv = np.linalg.pinv(J)
    dx = pinv @ dy
    null_basis = Vt[diag.rank:, :].T
    return {
        "minimum_norm_dx": dx,
        "residual": J @ dx - dy,
        "rank": diag.rank,
        "nullity": diag.nullity,
        "identified_unique": bool(diag.rank == J.shape[1]),
        "nullspace_basis": null_basis,
    }


class _Uncertain(ArithmeticError):
    """The solver did not supply enough evidence for this conclusion."""


def _observation_intervals(matrix, center, radius, state_axis, observation_axis):
    rows, columns = matrix.shape
    if isinstance(center, IntervalUncertainty):
        if radius is not None or not isinstance(state_axis, Axis) or not isinstance(observation_axis, Axis):
            raise ValueError("a named interval requires both Jacobian axes and no separate radius")
        if (rows, columns) != (len(observation_axis), len(state_axis)):
            raise ValueError("Jacobian shape does not match its axes")
        order = center.indices_for(observation_axis)
        radius = finite_array(center.radius, "radius", (rows,))[order]
        center = finite_array(center.center, "center", (rows,))[order]
    else:
        if state_axis is not None or observation_axis is not None:
            raise ValueError("use IntervalUncertainty when declaring Jacobian axes")
        # Legacy arrays describe a single positional system. No join by shape.
        center = finite_array(center, "center", (rows,))
        radius = finite_array(radius, "radius", (rows,))
    if np.any(radius < 0):
        raise ValueError("observation radii must be nonnegative")
    return center, radius


def _state_limits(state_bounds, dimension):
    if state_bounds is None:
        return []
    reject_masked_values(state_bounds, "state bounds")
    limits = np.asarray(state_bounds, dtype=object)
    if limits.shape != (dimension, 2):
        raise ValueError("expected one (lower, upper) pair per state coordinate")
    inequalities = []
    for index, (lower, upper) in enumerate(limits):
        for value, sign in ((lower, -1), (upper, 1)):
            if value is not None:
                endpoint = finite_array(value, "state limit", ()).item()
                normal = np.zeros(dimension)
                normal[index] = sign
                inequalities.append((normal, sign * endpoint))
        if lower is not None and upper is not None and lower > upper:
            raise ValueError("reversed state bounds")
    return inequalities


# HiGHS searches for active constraints and multipliers. Check its choices
# against exact ratios of the small benchmark's binary64 inputs.
_ratios = np.frompyfunc(Fraction, 1, 1)


def _inequalities(matrix, center, radius, state_limits, scales):
    # Form both sides *before* conversion back to float. Finite c+r can exceed
    # binary64 even though (c+r)/scale is small. Retain the original rows.
    coefficients = _ratios(np.vstack([matrix, -matrix]))
    # The caller has already settled every zero row. Keep its position for
    # witness checks but do not pass arbitrarily large tautologies to HiGHS.
    divisors = np.tile(_ratios(np.where(scales == 0, np.maximum(1., radius), scales)), 2)
    center, radius = _ratios(center), _ratios(radius)
    limits = np.concatenate([radius + center, radius - center])
    if state_limits:
        normals, bounds = zip(*state_limits)
        coefficients = np.vstack([coefficients, _ratios(np.array(normals))])
        limits = np.concatenate([limits, _ratios(np.array(bounds))])
        divisors = np.concatenate([divisors, _ratios(np.ones(len(bounds)))])
    return coefficients, limits, divisors


def _solve(cost, normals, limits):
    # State limits are explicit inequalities. No implicit x >= 0.
    return linprog(cost, A_ub=normals.astype(float), b_ub=limits.astype(float),
                   bounds=(None, None), method="highs")


def _on_equalities(rows, targets, candidate):
    """Recover an exact solution on the proposed active set.

    Only solve equalities on the solver's chosen support. Never search for
    alternative points or active sets. Inconsistent equations fail closed.
    """
    residual = targets - rows @ candidate
    if not np.any(residual):
        return candidate
    pivots = []
    for row, offset in zip(rows.copy(), residual):
        for column, previous, value in pivots:
            factor = row[column]
            if factor:
                row -= factor * previous
                offset -= factor * value
        if np.any(row):
            column = np.argmax(abs(row))
            pivots.append((column, row / row[column], offset / row[column]))
        elif offset:
            raise _Uncertain("inconsistent active constraints")
    correction = np.full(candidate.shape, Fraction(0), dtype=object)
    for column, row, value in reversed(pivots):
        correction[column] = value - row @ correction
    solution = candidate + correction
    if np.any(rows @ solution != targets):
        raise _Uncertain("could not reconstruct an exact certificate")
    return solution


def _verified_point(candidate, normals, limits, binding=None):
    """Check the complete vector against every original inequality and prior."""
    point = _ratios(finite_array(candidate, "solver witness", (normals.shape[1],)))
    slack = limits - normals @ point
    # No global absolute floor. Changing a row's unit scales both sides.
    tolerance = Fraction(1, 2**45) * (abs(limits) + abs(normals) @ abs(point))
    if np.any(slack < -tolerance):
        raise _Uncertain("candidate violates an observation or state bound")
    # A tolerance can span an entire narrow slab. Proximity to a boundary
    # does not imply equality. Start with the dual support and correct only
    # violations that remain, checking all original rows after each correction.
    near = abs(slack) <= tolerance
    if binding is not None:
        if not np.all(near[binding]):
            raise _Uncertain("nonbinding constraint has a nonzero multiplier")
        if np.any(slack[binding]):
            point = _on_equalities(normals[binding], limits[binding], point)
            slack = limits - normals @ point
    required = np.zeros(len(limits), dtype=bool) if binding is None else binding.copy()
    while np.any(slack < 0):
        violated = slack < 0
        if np.any(violated & (~near | required)):
            raise _Uncertain("no verified feasible witness")
        required |= violated
        point = _on_equalities(normals[required], limits[required], point)
        slack = limits - normals @ point
    return point


def _verified_endpoint(solution, cost, original, normalized):
    # With free variables the multipliers must be nonnegative and sum the
    # binding normals to -cost. This checks optimality as well as feasibility.
    normals, limits = original
    marginals = getattr(getattr(solution, "ineqlin", None), "marginals", None)
    multipliers = -finite_array(marginals, "multipliers", limits.shape)
    binding = multipliers != 0
    point = _verified_point(solution.x, normals, limits, binding)
    weights = _on_equalities(normalized[binding].T, _ratios(-cost), _ratios(multipliers[binding]))
    if np.any(weights < 0):
        raise _Uncertain("invalid endpoint multipliers")
    objective = float(_ratios(cost) @ point)
    reported = finite_array(solution.fun, "solver objective", ()).item()
    if not (math.isclose(objective, reported, rel_tol=1e-12) and
            math.isclose(objective, cost @ solution.x, rel_tol=1e-12)):
        raise _Uncertain("endpoint and objective disagree")
    return point


def _verify_empty(normals, limits):
    """Require a nonnegative combination giving 0 <= a negative number."""
    count = len(limits)
    equations = np.vstack([normals.T, _ratios(np.ones(count))])
    targets = _ratios(np.r_[np.zeros(normals.shape[1]), 1.])
    proof = linprog(limits.astype(float), A_eq=equations.astype(float),
                    b_eq=targets.astype(float), bounds=(0, None), method="highs")
    if not proof.success:
        raise _Uncertain("missing infeasibility certificate")
    candidate = finite_array(proof.x, "infeasibility multipliers", (count,))
    support = candidate > 0
    weights = _on_equalities(equations[:, support], targets, _ratios(candidate[support]))
    if np.any(weights < 0) or weights @ limits[support] >= 0:
        raise _Uncertain("unverified infeasibility certificate")


def _verify_direction(cost, normals):
    # A feasible point plus A d <= 0 and cost.d <= -1 gives a feasible ray.
    rows = np.vstack([normals, _ratios(cost)])
    targets = _ratios(np.r_[np.zeros(len(normals)), -1.])
    ray = _solve(np.zeros_like(cost), rows, targets)
    if not ray.success:
        raise _Uncertain("missing unbounded direction")
    _verified_point(ray.x, rows, targets)


def _empty_endpoints(dimension):
    return {
        side + suffix: [None] * dimension
        for side in ("lower", "upper")
        for suffix in ("", "_witness", "_candidate", "_ratio")
    }


def _check_extrema(result, original, normalized):
    normals, limits = normalized
    dimension = normals.shape[1]
    problems = []
    for cost in np.eye(dimension):
        low, high = (_solve(objective, normals, limits) for objective in (cost, -cost))
        result["solver_status"].append((low.status, high.status))
        problems.extend(((cost, low), (-cost, high)))

    statuses = {solution.status for _, solution in problems}
    if statuses == {2}:
        _verify_empty(normals, limits)
        return "infeasible"
    if not statuses <= {0, 3}:
        raise _Uncertain("solver failure or inconsistent feasibility reports")
    if statuses == {3}:
        base = _solve(np.zeros(dimension), normals, limits)
        if not base.success:
            raise _Uncertain("missing feasible point for unbounded set")
        _verified_point(base.x, *original)

    for index, (cost, solution) in enumerate(problems):
        coordinate, upper = divmod(index, 2)
        side = "upper" if upper else "lower"
        if solution.status == 3:
            _verify_direction(cost, normals)
            continue
        if not solution.success:
            raise _Uncertain("solver did not confirm its endpoint")
        point = _verified_endpoint(solution, cost, original, normals)
        endpoint = point[coordinate]
        witness = point.astype(float)
        if np.any((witness == 0) & (point != 0)):
            raise _Uncertain("witness underflows binary64")
        result[side + "_candidate"][coordinate] = np.asarray(solution.x, dtype=float).tolist()
        result[side + "_witness"][coordinate] = witness.tolist()
        result[side + "_ratio"][coordinate] = endpoint.as_integer_ratio()
        result[side][coordinate] = float(endpoint)
    for low, high in zip(result["lower_ratio"], result["upper_ratio"]):
        if low is None or high is None:
            continue
        lower, upper = Fraction(*low), Fraction(*high)
        if lower > upper:
            raise _Uncertain("reversed endpoints")
        if lower < upper and float(lower) == float(upper):
            raise _Uncertain("distinct endpoints collapse in binary64")
    return "unbounded" if 3 in statuses else "bounded"


def inverse_interval_bounds(
    J: np.ndarray,
    y_center: np.ndarray | IntervalUncertainty,
    y_radius: np.ndarray | None = None,
    state_bounds: list[tuple[float | None, float | None]] | None = None,
    *,
    state_axis: Axis | None = None,
    observation_axis: Axis | None = None,
) -> dict:
    """Project the joint set |J x - center| <= radius onto each state axis.

    Supply a named interval and both Jacobian axes, or three co-ordered
    positional arrays. State bounds and witnesses always use column order.
    See reports/inverse_uncertainty.md for evidence and status conventions.
    """
    matrix = finite_array(J, "Jacobian")
    if matrix.ndim != 2 or 0 in matrix.shape:
        raise ValueError("expected a nonempty matrix")
    center, radius = _observation_intervals(matrix, y_center, y_radius, state_axis, observation_axis)
    dimension = matrix.shape[1]
    state_limits = _state_limits(state_bounds, dimension)
    scales = np.max(abs(matrix), axis=1)
    result = dict(state_axis=state_axis, observation_axis=observation_axis,
                  row_scales=scales.tolist(), solver_status=[],
                  **_empty_endpoints(dimension))
    impossible = np.flatnonzero((scales == 0) & (abs(center) > radius))
    if impossible.size:
        return dict(result, status="infeasible", contradictory_zero_row=int(impossible[0]))

    normals, limits, divisors = _inequalities(matrix, center, radius, state_limits, scales)
    normalized = (normals / divisors[:, None], limits / divisors)
    try:
        result["status"] = _check_extrema(result, (normals, limits), normalized)
    except (ArithmeticError, ValueError) as error:
        # One bad witness casts doubt on the common feasible set. Do not
        # publish even a partial interval in any coordinate.
        result.update(status="numerical_uncertainty", reason=str(error),
                      **_empty_endpoints(dimension))
    return result
