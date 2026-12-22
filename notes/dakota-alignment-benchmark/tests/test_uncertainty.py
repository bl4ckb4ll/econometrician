from fractions import Fraction
from itertools import permutations, product

import numpy as np
import pytest
from dakota_benchmark.uncertainty import (
    Axis, CovarianceUncertainty, LatentSystematic, IntervalUncertainty,
    SymbolicUncertainty, combine_independent_covariances, propagate_linear,
)


WHEELS = Axis(("s1/driver/0", "s1/passenger/0"), ("deg", "deg"))
DIFFERENCE = Axis(("difference",), ("deg",))
SOURCES = Axis(("level_zero", "steering_zero"), ("deg", "rad"))


def permuted(axis, order):
    return Axis(tuple(axis.labels[i] for i in order), tuple(axis.units[i] for i in order))


def test_correlated_error_is_not_naive_rss():
    J = np.array([[1.0, 1.0]])
    cov = np.array([[1.0, 0.8], [0.8, 1.0]])
    part = CovarianceUncertainty(cov, WHEELS, "test")
    out = propagate_linear(J, input_axis=WHEELS, output_axis=Axis(("sum",), ("deg",)),
                           covariance_parts=[part])
    assert np.allclose(out.covariance_parts[0].covariance, [[3.6]])
    assert not np.allclose(out.covariance_parts[0].covariance, [[2.0]])


def test_shared_systematic_loadings_survive_as_a_named_source():
    source = Axis(("level_zero",), ("deg",))
    systematic = LatentSystematic(
        loadings=np.array([[1.0], [1.0]]),
        latent_covariance=np.array([[0.25]]),
        axis=WHEELS, latent_axis=source, provenance="same level setup")
    out = propagate_linear(np.eye(2), input_axis=WHEELS, output_axis=WHEELS,
                           systematic_parts=[systematic])
    assert np.allclose(out.systematic_parts[0].loadings, [[1.0], [1.0]])
    result = propagate_linear([[1, -1]], input_axis=WHEELS, output_axis=DIFFERENCE,
                              systematic_parts=out.systematic_parts).systematic_parts[0]
    np.testing.assert_array_equal(result.loadings, [[0]])
    assert result.latent_axis == source
    assert result.provenance == "same level setup"


def test_interval_and_symbolic_stay_separate():
    J = np.array([[2.0, -1.0]])
    interval = IntervalUncertainty(np.zeros(2), np.array([0.5, 1.0]), WHEELS, "bounded")
    symbolic = SymbolicUncertainty(np.eye(2), WHEELS, SOURCES, "unknown tolerance")
    out = propagate_linear(J, input_axis=WHEELS, output_axis=DIFFERENCE,
                           interval_parts=[interval], symbolic_parts=[symbolic])
    assert np.allclose(out.interval_parts[0].radius, [2.0])
    assert np.allclose(out.symbolic_parts[0].coefficients, [[2.0, -1.0]])
    assert not out.covariance_parts


def test_driver_variance_uses_driver_from_both_sources():
    driver = Axis(("s1/driver/0",), ("deg",))
    first = CovarianceUncertainty(np.diag([1, 9]), WHEELS, "A")
    second = CovarianceUncertainty(np.diag([4, 16]), permuted(WHEELS, (1, 0)), "B")
    for parts in ([first, second], [second, first]):
        total = combine_independent_covariances(parts, axis=WHEELS)
        np.testing.assert_array_equal(total, np.diag([17, 13]))
        out = propagate_linear([[1, 0]], input_axis=WHEELS, output_axis=driver,
                               covariance_parts=parts)
        assert {p.provenance: p.covariance.item() for p in out.covariance_parts} == {"A": 1, "B": 16}
        assert all(p.labels == driver.labels and p.units == driver.units for p in out.covariance_parts)


READINGS = Axis(("s1/driver/0", "s1/passenger/0", "s2/driver/0"), ("deg", "deg", "rad"))
OUTPUT = Axis(("contrast", "combined"), ("deg", "deg"))
JACOBIAN = np.array([[1, -1, 0], [0, 1, 2]])
ORDERS = list(permutations(range(3)))


def test_reordering_terms_does_not_lose_small_contributions_to_a_contrast():
    axis = Axis(("a", "b", "c"), ("deg",) * 3)
    box = IntervalUncertainty([1e16, 1., -1e16], [0, 0, 0], axis, "synthetic")
    parts = [CovarianceUncertainty([[1e16, cross], [cross, 1e16]], WHEELS, str(index))
             for index, cross in enumerate([1e16, 1., -1e16])]
    for order in ORDERS:
        out = propagate_linear([[1, 1, 1]], input_axis=permuted(axis, order),
                               output_axis=DIFFERENCE, interval_parts=[box])
        assert out.interval_parts[0].center.item() == 1
        total = combine_independent_covariances([parts[i] for i in order], axis=WHEELS)
        assert total[0, 1] == total[1, 0] == 1


def test_independent_permutations_of_correlated_matrices_and_jacobian_columns():
    first = np.array([[4, 1, 2], [1, 9, -3], [2, -3, 16]])
    second = np.array([[9, -1, 3], [-1, 4, 1], [3, 1, 25]])
    for a, b, columns in product(ORDERS, repeat=3):
        parts = [
            CovarianceUncertainty(first[np.ix_(a, a)], permuted(READINGS, a), "A"),
            CovarianceUncertainty(second[np.ix_(b, b)], permuted(READINGS, b), "B"),
        ]
        total = combine_independent_covariances(parts, axis=READINGS)
        np.testing.assert_array_equal(total, [[13, 0, 5], [0, 13, -2], [5, -2, 41]])
        out = propagate_linear(JACOBIAN[:, columns], input_axis=permuted(READINGS, columns),
                               output_axis=OUTPUT, covariance_parts=parts)
        np.testing.assert_array_equal(out.covariance_parts[0].covariance, [[11, 2], [2, 61]])
        np.testing.assert_array_equal(out.covariance_parts[1].covariance, [[15, -1], [-1, 108]])
        # 3 * combined - 2 * contrast has variance 9*169 - 12*1 + 4*26.
        final = propagate_linear([[3, -2]], input_axis=permuted(OUTPUT, (1, 0)),
                                 output_axis=DIFFERENCE, covariance_parts=out.covariance_parts)
        summed = combine_independent_covariances(final.covariance_parts, axis=DIFFERENCE)
        np.testing.assert_array_equal(summed, [[1613]])


def test_box_and_loading_rows_permute_independently_of_source_columns():
    latent = [[4, 1], [1, 9]]
    symbols = Axis(("epsilon_1", "epsilon_2"), ("deg", "deg"))
    for box, loading, symbolic in product(ORDERS, repeat=3):
        interval = IntervalUncertainty(
            np.array([8, 5, -2])[list(box)], np.array([1, 2, 4])[list(box)],
            permuted(READINGS, box), "range")
        shared = LatentSystematic(
            np.array([[1, 2], [1, -2], [3, 4]])[list(loading)], latent,
            permuted(READINGS, loading), SOURCES, "shared")
        unknown = SymbolicUncertainty(
            np.array([[2, -3], [-4, 5], [3, 1]])[list(symbolic)],
            permuted(READINGS, symbolic), symbols, "unknown")
        out = propagate_linear(JACOBIAN, input_axis=READINGS, output_axis=OUTPUT,
                               interval_parts=[interval], systematic_parts=[shared],
                               symbolic_parts=[unknown])
        np.testing.assert_array_equal(out.interval_parts[0].center, [3, 1])
        np.testing.assert_array_equal(out.interval_parts[0].radius, [3, 10])
        np.testing.assert_array_equal(out.systematic_parts[0].loadings, [[0, 4], [7, 6]])
        np.testing.assert_array_equal(out.symbolic_parts[0].coefficients, [[6, -8], [2, 7]])
        final = propagate_linear([[3, -2]], input_axis=permuted(OUTPUT, (1, 0)),
                                 output_axis=DIFFERENCE, interval_parts=out.interval_parts,
                                 systematic_parts=out.systematic_parts, symbolic_parts=out.symbolic_parts)
        bound, common, formal = final.interval_parts[0], final.systematic_parts[0], final.symbolic_parts[0]
        assert bound.axis == common.axis == formal.axis == DIFFERENCE
        assert common.latent_axis == SOURCES and formal.epsilon_axis == symbols
        np.testing.assert_array_equal(common.latent_covariance, latent)
        np.testing.assert_array_equal(bound.center, [-3])
        np.testing.assert_array_equal(bound.radius, [36])
        np.testing.assert_array_equal(common.loadings, [[21, 10]])
        np.testing.assert_array_equal(formal.coefficients, [[-6, 37]])


@pytest.mark.parametrize("labels, units", [
    ((), ()), (("a", "a"), ("deg", "rad")), (("a",), ()), (("a",), ("",)),
    ((" ",), ("deg",)), ((None,), ("deg",)), ("a", "d"), (("a",), (None,)),
])
def test_invalid_axes(labels, units):
    with pytest.raises(ValueError):
        Axis(labels, units)


@pytest.mark.parametrize("axis", [
    None, WHEELS.labels, Axis(("s1/driver/0",), ("deg",)),
    Axis(("s2/driver/0", "s1/passenger/0"), WHEELS.units),
    Axis(WHEELS.labels, ("deg", "rad")),
])
def test_every_input_requires_compatible_coordinates_and_units(axis):
    covariance = CovarianceUncertainty(np.eye(2), axis, "test")
    with pytest.raises(ValueError, match="test"):
        combine_independent_covariances([covariance], axis=WHEELS)
    for parts in (
        dict(covariance_parts=[covariance]),
        dict(interval_parts=[IntervalUncertainty([0, 0], [1, 1], axis, "test")]),
        dict(systematic_parts=[LatentSystematic(np.eye(2), np.eye(2), axis, SOURCES, "test")]),
        dict(symbolic_parts=[SymbolicUncertainty(np.eye(2), axis, SOURCES, "test")]),
    ):
        with pytest.raises(ValueError, match="test"):
            propagate_linear([[1, 0]], input_axis=WHEELS, output_axis=DIFFERENCE, **parts)


def test_no_positional_fallback_or_implicit_units():
    with pytest.raises(TypeError, match="input_axis"):
        propagate_linear([[1, 0]])
    with pytest.raises(ValueError, match="output"):
        propagate_linear([[1, 0]], input_axis=WHEELS, output_axis=None)
    with pytest.raises(ValueError, match="one covariance"):
        combine_independent_covariances([], axis=WHEELS)
    for bad in ([[1]], [[1, np.nan]], [[1, "2"]], [[1, True]], [[1, 2j]]):
        with pytest.raises(ValueError, match="Jacobian"):
            propagate_linear(bad, input_axis=WHEELS, output_axis=DIFFERENCE)


def test_nested_masks_cannot_turn_missing_values_into_observations():
    row = np.ma.array([1, 999], mask=[False, True])
    box = IntervalUncertainty([1, 1], [0, 0], WHEELS, "two readings")
    with pytest.raises(ValueError, match="Jacobian.*masked"):
        propagate_linear([row], input_axis=WHEELS, output_axis=DIFFERENCE,
                         interval_parts=[box])

    # A hidden zero would silently assert that the readings are uncorrelated.
    masked = (np.ma.array([1, 0], mask=[False, True]), [0, 1])
    source = CovarianceUncertainty(masked, WHEELS, "instrument")
    with pytest.raises(ValueError, match="instrument.*masked"):
        combine_independent_covariances([source], axis=WHEELS)
    with pytest.raises(ValueError, match="instrument.*masked"):
        propagate_linear([[1, -1]], input_axis=WHEELS, output_axis=DIFFERENCE,
                         covariance_parts=[source])
    control = CovarianceUncertainty(([1, 0], [0, 1]), WHEELS, "instrument")
    np.testing.assert_array_equal(combine_independent_covariances([control], axis=WHEELS), np.eye(2))


def test_input_conversion_cannot_silently_erase_an_exact_difference():
    for lossy in (
        [[1.0, 2**53 + 1]], [[1, Fraction(1, 3)]],
        np.array([[1, 2**53 + 1]], dtype=np.int64),
        np.array([[1, 2**63 + 1]], dtype=np.uint64),
        [[1, np.uint64(2**63 + 1)]],
    ):
        with pytest.raises(ValueError, match="binary64"):
            propagate_linear(lossy, input_axis=WHEELS, output_axis=DIFFERENCE)
    if np.finfo(np.longdouble).eps < np.finfo(float).eps:
        wider = np.array([[1, 1 + np.finfo(np.longdouble).eps]])
        with pytest.raises(ValueError, match="binary64"):
            propagate_linear(wider, input_axis=WHEELS, output_axis=DIFFERENCE)
    out = propagate_linear([[2**53, Fraction(1, 2)]], input_axis=WHEELS,
                           output_axis=DIFFERENCE,
                           interval_parts=[IntervalUncertainty([0, 1], [1, 0], WHEELS, "test")])
    assert out.interval_parts[0].center.item() == 0.5
    assert out.interval_parts[0].radius.item() == 2**53


@pytest.mark.parametrize("scale", [2.**-40, 1., 2.**40])
def test_covariance_validation_and_difference_are_invariant_to_rescaling_one_coordinate(scale):
    axis = Axis(WHEELS.labels, ("deg", f"scaled_{scale:g}"))
    difference = [[1, -1 / scale]]
    for correlation, variance in [(1, 0), (0, 2), (-1, 4)]:
        cross = scale * correlation
        part = CovarianceUncertainty([[1, cross], [cross, scale**2]], axis, "two readings")
        interval = IntervalUncertainty([0, 0], [1, scale], axis, "two bounds")
        out = propagate_linear(difference, input_axis=axis, output_axis=DIFFERENCE,
                               covariance_parts=[part], interval_parts=[interval])
        assert out.covariance_parts[0].covariance.item() == variance
        assert out.interval_parts[0].radius.item() == 2
    for bad in ([[1, 2*scale], [2*scale, scale**2]], [[1, scale], [0, scale**2]],
                [[1, 0], [0, -scale**2]], [[0, scale], [scale, scale**2]],
                [[1, 0], [0, np.inf]], [[1]]):
        covariance = CovarianceUncertainty(bad, axis, "instrument")
        systematic = LatentSystematic(np.eye(2), bad, axis, SOURCES, "instrument")
        # Projection onto only the first coordinate can conceal the bad direction.
        with pytest.raises(ValueError, match="instrument"):
            propagate_linear([[1, 0]], input_axis=axis, output_axis=DIFFERENCE,
                             covariance_parts=[covariance])
        with pytest.raises(ValueError, match="instrument"):
            propagate_linear([[1, 0]], input_axis=axis, output_axis=DIFFERENCE,
                             systematic_parts=[systematic])
        with pytest.raises(ValueError, match="instrument"):
            combine_independent_covariances([covariance], axis=axis)


def test_pairwise_correlations_alone_do_not_establish_positive_semidefiniteness():
    invalid = [[1, -.75, -.75], [-.75, 1, -.75], [-.75, -.75, 1]]
    part = CovarianceUncertainty(invalid, READINGS, "joint")
    with pytest.raises(ValueError, match="positive semidefinite"):
        combine_independent_covariances([part], axis=READINGS)


def test_invalid_boxes_and_source_columns():
    for part in (
        IntervalUncertainty([0, 0], [1, -1], WHEELS, "box"),
        IntervalUncertainty([0, 0], [1, np.inf], WHEELS, "box"),
        IntervalUncertainty([np.nan, 0], [1, 1], WHEELS, "box"),
        IntervalUncertainty([0], [1, 1], WHEELS, "box"),
    ):
        with pytest.raises(ValueError, match="box"):
            propagate_linear([[1, -1]], input_axis=WHEELS, output_axis=DIFFERENCE,
                             interval_parts=[part])
    for bad in ([[1], [1]], [[1, 2], [3, np.nan]]):
        with pytest.raises(ValueError, match="shared"):
            propagate_linear([[1, 0]], input_axis=WHEELS, output_axis=DIFFERENCE,
                             systematic_parts=[LatentSystematic(bad, np.eye(2), WHEELS, SOURCES, "shared")])
        with pytest.raises(ValueError, match="unknown"):
            propagate_linear([[1, 0]], input_axis=WHEELS, output_axis=DIFFERENCE,
                             symbolic_parts=[SymbolicUncertainty(bad, WHEELS, SOURCES, "unknown")])
