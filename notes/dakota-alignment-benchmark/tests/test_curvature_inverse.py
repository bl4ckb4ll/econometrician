import math
from fractions import Fraction
from itertools import combinations, permutations

import numpy as np
import pytest
from dakota_benchmark import inverse
from dakota_benchmark.inverse import inverse_interval_bounds
from dakota_benchmark.uncertainty import Axis, IntervalUncertainty
from dakota_benchmark.curvature import (
    nearest_curve_second_derivative, nearest_curve_inverse_sensitivity,
    sweep_second_derivative, project_curvature_jacobian_definition,
    CurvatureJacobianNotRecovered,
)


def test_recovered_nearest_curve_formula():
    assert math.isclose(nearest_curve_second_derivative(2.0, 0.25), 0.5)
    assert math.isclose(nearest_curve_inverse_sensitivity(0.1, 2.0, 0.25), 0.2)


def test_nearest_curve_singularity_is_not_inverted():
    with pytest.raises(ZeroDivisionError):
        nearest_curve_inverse_sensitivity(1.0, 2.0, 0.5)


def test_sweep_second_derivative():
    assert math.isclose(sweep_second_derivative(0.0, 7.0, 3.0), 3.0)


def test_project_specific_curvature_jacobian_is_not_invented():
    with pytest.raises(CurvatureJacobianNotRecovered):
        project_curvature_jacobian_definition()


@pytest.mark.parametrize("scale", [2.**-970, 2.**-32, 2.**-24, .003, 1., 1000., 2.**970])
def test_units_cannot_remove_a_contradiction_or_widen_a_prior(scale):
    matrix = np.array([[1.], [scale]])
    center = np.array([0., scale])
    radius = np.array([.25, scale / 4])
    for order in ([0, 1], [1, 0]):
        empty = inverse_interval_bounds(matrix[order], center[order], radius[order])
        assert empty["status"] == "infeasible"
        assert empty["lower"] == empty["upper"] == [None]
        assert empty["row_scales"] == matrix[order, 0].tolist()
    for index, expected in ((0, (-.25, .25)), (1, (.75, 1.25))):
        prior = None if index == 0 else [(0., 2.)]
        result = inverse_interval_bounds(matrix[[index]], center[[index]], radius[[index]], prior)
        assert result["status"] == "bounded"
        assert (result["lower"][0], result["upper"][0]) == expected


def test_every_endpoint_has_a_full_witness_in_original_units():
    # In the original units 3 <= x+y <= 5 and 1 <= x-y <= 3.
    # Adding and subtracting gives x in [2,4] and y in [0,2].
    for scale in ([1., 1.], [2.**-80, 2.**70], [2.**80, 2.**-70]):
        for order in ([0, 1], [1, 0]):
            matrix = (np.array([[1, 1], [1, -1]]) * np.array(scale)[:, None])[order]
            center = (np.array([4, 2]) * scale)[order]
            radius = np.array(scale)[order]
            for columns in ([0, 1], [1, 0]):
                problem = matrix[:, columns]
                result = inverse_interval_bounds(problem, center, radius)
                assert result["status"] == "bounded"
                for side, expected in (("lower", [2, 0]), ("upper", [4, 2])):
                    np.testing.assert_array_equal(result[side], np.array(expected)[columns])
                    for index, witness in enumerate(result[side + "_witness"]):
                        assert witness[index] == result[side][index]
                        assert np.all(abs(problem @ witness - center) <= radius)


def test_named_inverse_aligns_the_observation_box_and_preserves_state_order():
    states = Axis(("a", "b"), ("mm", "deg"))
    observations = Axis(("s1/driver/0", "s2/driver/0"), ("deg", "rad"))
    reversed_axis = Axis(observations.labels[::-1], observations.units[::-1])
    readings = IntervalUncertainty([4., 2.], [1., .5], reversed_axis, "synthetic")
    axes = dict(state_axis=states, observation_axis=observations)
    result = inverse_interval_bounds(np.eye(2), readings, **axes)
    assert result["state_axis"] == states and result["observation_axis"] == observations
    assert result["lower"] == [1.5, 3.] and result["upper"] == [2.5, 5.]
    with pytest.raises(ValueError, match="unit mismatch"):
        wrong = Axis(observations.labels, ("deg", "deg"))
        inverse_interval_bounds(np.eye(2), readings, state_axis=states, observation_axis=wrong)
    with pytest.raises(ValueError, match="axes"):
        inverse_interval_bounds(np.eye(2), readings)
    with pytest.raises(ValueError, match="IntervalUncertainty"):
        inverse_interval_bounds(np.eye(2), readings.center, readings.radius, **axes)


def test_zero_rows_unbounded_rays_and_prior_constraints():
    impossible = inverse_interval_bounds([[0]], [1e-250], [0])
    assert impossible["status"] == "infeasible"
    assert impossible["contradictory_zero_row"] == 0 and not impossible["solver_status"]
    tautology = inverse_interval_bounds([[0], [1]], [1e308, 1], [1e308, 0])
    assert tautology["lower"] == tautology["upper"] == [1]
    free = inverse_interval_bounds([[1, 1]], [1], [0])
    assert free["status"] == "unbounded"
    assert free["lower"] == free["upper"] == [None, None]
    half_line = inverse_interval_bounds([[0, 1]], [2], [.5], [(-3, None), (1, 2)])
    assert half_line["status"] == "unbounded"
    assert half_line["lower"] == [-3, 1.5] and half_line["upper"] == [None, 2]
    assert half_line["upper_witness"][0] is None
    assert inverse_interval_bounds([[1]], [2], [0], [(0, 1)])["status"] == "infeasible"


def test_nontrivial_empty_set_and_exact_boundary_roundoff():
    # The first two readings allow only x+y <= 2, the third requires at least 3.
    empty = inverse_interval_bounds([[1, 0], [0, 1], [1, 1]], [0, 0, 4], [1, 1, 1])
    assert empty["status"] == "infeasible"
    third = inverse_interval_bounds([[3]], [1], [0])
    assert third["lower"] == third["upper"] == [1/3]
    assert third["lower_ratio"] == third["upper_ratio"] == [(1, 3)]
    huge = inverse_interval_bounds([[1e308]], [1e308], [1e308])
    assert huge["lower"] == [0] and huge["upper"] == [2]
    adjacent = inverse_interval_bounds([[1], [1]], [1, math.nextafter(1., 2.)], [0, 0])
    assert adjacent["status"] in {"infeasible", "numerical_uncertainty"}
    assert adjacent["lower"] == adjacent["upper"] == [None]


def test_close_limits_are_not_two_equalities():
    for factor in (2.**-200, 1., 2.**200):
        radius = 1e-15
        result = inverse_interval_bounds([[factor]], [factor], [factor * radius])
        assert result["status"] == "bounded"
        assert result["lower"] == [1 - radius] and result["upper"] == [1 + radius]
        for side, sign in (("lower", -1), ("upper", 1)):
            assert Fraction(*result[side + "_ratio"][0]) == 1 + sign * Fraction(radius)
    unresolved = inverse_interval_bounds([[1]], [1], [1e-20])
    assert unresolved["status"] == "numerical_uncertainty"
    assert unresolved["lower"] == unresolved["upper"] == [None]
    assert "collapse" in unresolved["reason"]


def test_permuting_rows_cannot_widen_or_reverse_a_singleton():
    # The first two equations force x = -10 and y = 1. The third is redundant.
    matrix = np.array([[-9, -1], [8, 4], [-1, -1]])
    center = np.array([89, -76, 9])
    for order in permutations(range(3)):
        result = inverse_interval_bounds(matrix[list(order)], center[list(order)],
                                         [0] * 3, [(-10, 10)] * 2)
        assert result["status"] == "bounded"
        assert result["lower"] == result["upper"] == [-10., 1.]
        for side in ("lower", "upper"):
            assert result[side + "_ratio"] == [(-10, 1), (1, 1)]
            assert result[side + "_witness"] == [[-10, 1], [-10, 1]]
            np.testing.assert_allclose(result[side + "_candidate"], [[-10, 1], [-10, 1]])


def test_masked_state_limit_cannot_become_a_prior():
    limits = [np.ma.array([0, 1], mask=[False, True])]
    with pytest.raises(ValueError, match="state bounds.*masked"):
        inverse_interval_bounds([[1]], [2], [.5], limits)


@pytest.mark.parametrize("fault", ["other_coordinate", "prior", "objective", "interior",
                                    "disagree", "timeout", "false_empty", "false_ray"])
def test_solver_claims_require_independent_evidence(monkeypatch, fault):
    solve = inverse.linprog
    calls = 0

    def faulty_solver(*args, **kwargs):
        nonlocal calls
        answer = solve(*args, **kwargs)
        calls += 1
        if calls <= 4 and fault in ("false_empty", "false_ray"):
            answer.status = 2 if fault == "false_empty" else 3
            answer.success = False
        elif calls == 4:  # spoil the last endpoint after three plausible results
            if fault == "other_coordinate":
                answer.x[0] = 5  # violates only the tiny observation
            elif fault == "prior":
                answer.x[0] = -1  # satisfies both observations, violates prior
            elif fault == "objective":
                answer.fun += 1
            elif fault == "interior":
                answer.x[1] = answer.fun = 0  # feasible but not maximal
            elif fault in ("disagree", "timeout"):
                answer.status = 2 if fault == "disagree" else 1
                answer.success = False
        return answer

    monkeypatch.setattr(inverse, "linprog", faulty_solver)
    tiny = 2.**-50
    result = inverse_interval_bounds([[tiny, 0], [0, 1]], [0, 0], [tiny, 1],
                                     [(0, 10), (None, None)])
    assert result["status"] == "numerical_uncertainty"
    assert result["lower"] == result["upper"] == [None, None]
    assert result["lower_witness"] == result["upper_witness"] == [None, None]


@pytest.mark.parametrize("arguments", [
    ([], [], []), ([1], [0], [1]), ([[]], [0], [1]), ([[1]], [0, 1], [1]),
    ([[1]], [0], [-1]), ([[1]], [math.nan], [1]), ([[math.inf]], [0], [1]),
    ([[1]], [0], [math.inf]), ([[1j]], [0], [1]), ([[True]], [0], [1]),
    ([[1]], [0], ["1"]), ([[1]], [0], [1], []), ([[1]], [0], [1], [(1, 0)]),
    ([[1]], [0], [1], [(None, math.inf)]), ([[1]], [0], [1], [(0,)]),
    ([[1], [1]], [2**53, 2**53 + 1], [0, 0]),
])
def test_malformed_inverse_is_an_input_error(arguments):
    with pytest.raises(ValueError):
        inverse_interval_bounds(*arguments)


def _vertices_in_square(matrix, center, radius):
    """Independent oracle. Intersect each pair of boundary lines by determinants."""
    normals = np.vstack([matrix, -matrix, np.eye(2, dtype=int), -np.eye(2, dtype=int)])
    limits = np.r_[center + radius, radius - center, 10, 10, 10, 10]
    lines = [(int(a), int(b), int(limit)) for (a, b), limit in zip(normals, limits)]
    for (a, b, first), (c, d, second) in combinations(lines, 2):
        determinant = a*d - b*c
        if determinant:
            x = Fraction(first*d - b*second, determinant)
            y = Fraction(a*second - first*c, determinant)
            if all(left*x + right*y <= limit for left, right, limit in lines):
                yield x, y


def test_rescaled_projections_against_exact_planar_intersections():
    random = np.random.default_rng(213)
    for _ in range(200):
        size = random.integers(1, 6)
        matrix = random.integers(-8, 9, size=(size, 2))
        center = random.integers(-20, 21, size=size)
        radius = random.integers(0, 9, size=size)
        vertices = list(_vertices_in_square(matrix, center, radius))
        # The square makes the set compact. Even a feasible segment or point
        # has a vertex, so an empty list establishes infeasibility.
        factors = np.exp2(random.integers(-900, 900, size=size))
        for scale, step in ((np.ones(size), 1), (factors, -1)):
            answer = inverse_interval_bounds(
                (matrix * scale[:, None])[::step], (center * scale)[::step],
                (radius * scale)[::step], [(-10, 10), (-10, 10)])
            if not vertices:
                assert answer["status"] == "infeasible"
                continue
            assert answer["status"] == "bounded"
            for side, extremum in (("lower", min), ("upper", max)):
                expected = [extremum(column) for column in zip(*vertices)]
                assert answer[side + "_ratio"] == [value.as_integer_ratio() for value in expected]
                assert answer[side] == [float(value) for value in expected]
