import io
import itertools
import json
import math
import unittest
from decimal import Decimal
from fractions import Fraction
from unittest.mock import patch

from bootstrap_conformance import BootstrapInputError, bootstrap_mean, main


class BootstrapConformanceTests(unittest.TestCase):
    def base_record(self):
        return {
            "observed": [1, 2, 3, 4],
            "sampling": "iid",
            "resampling_unit": "observation",
            "estimator": "mean",
            "interval": "basic_bootstrap",
            "mode": "exact",
            "alpha": 0.05,
        }

    def assert_refusal(self, record, code, text):
        with self.assertRaisesRegex(BootstrapInputError, text) as caught:
            bootstrap_mean(record)
        self.assertEqual(caught.exception.code, code)

    def test_exact_small_sample_numeric_oracle(self):
        answer = bootstrap_mean(self.base_record())
        self.assertEqual(answer["estimate"], 2.5)
        self.assertAlmostEqual(answer["standard_error"], math.sqrt(5) / 4, places=14)
        self.assertEqual(answer["bootstrap_quantiles"], [1.5, 3.5])
        self.assertEqual(answer["interval"], [1.5, 3.5])
        self.assertEqual(answer["resampling"]["resamples"], 256)
        self.assertIs(answer["resampling"]["replacement"], True)
        self.assertIs(answer["monte_carlo_error"], False)
        self.assertIs(answer["guaranteed_valid_coverage"], False)

    def test_negative_observations_are_valid_for_a_mean(self):
        record = self.base_record()
        record["observed"] = [-1, 1]
        answer = bootstrap_mean(record)
        self.assertEqual(answer["estimate"], 0)
        self.assertAlmostEqual(answer["standard_error"], math.sqrt(0.5), places=14)

    def test_both_ends_at_a_tied_cumulative_mass(self):
        record = dict(self.base_record(), observed=[-2, 3, 3, 3, 8])
        # In 3125 ordered draws, ranks 111, 112, 3014 and 3015 give 0, 1, 5 and 6.
        for alpha, ranks, quantiles, interval in (
            (math.nextafter(0.07104, 0), [111, 3015], [0, 6], [0, 6]),
            (Fraction(222, 3125), [111, 3014], [0, 5], [1, 6]),
            (0.07104, [112, 3014], [1, 5], [1, 5]),
        ):
            with self.subTest(alpha=alpha):
                answer = bootstrap_mean(dict(record, alpha=alpha))
                self.assertEqual(Fraction(*answer["alpha_ratio"]), Fraction(alpha))
                self.assertEqual(answer["quantile_ranks_one_based"], ranks)
                self.assertEqual(answer["bootstrap_quantiles"], quantiles)
                self.assertEqual(answer["interval"], interval)

    def test_each_rank_is_first_to_reach_its_exact_probability(self):
        for observed in ([1, 2], [-1, 0, 1], [1, 1, 1, 1]):
            count = len(observed) ** len(observed)
            for mass in range(1, (count + 1) // 2):
                boundary = Fraction(2 * mass, count)
                for alpha in (
                    math.nextafter(float(boundary), 0),
                    boundary,
                    math.nextafter(float(boundary), 1),
                ):
                    record = dict(self.base_record(), observed=observed, alpha=alpha)
                    ranks = bootstrap_mean(record)["quantile_ranks_one_based"]
                    tail = Fraction(alpha) / 2
                    for rank, probability in zip(ranks, (tail, 1 - tail)):
                        self.assertLess(Fraction(rank - 1, count), probability)
                        self.assertLessEqual(probability, Fraction(rank, count))

    def test_reordering_observations_preserves_mean_and_interval(self):
        record = dict(self.base_record(), observed=[1e16, 1.0, -1e16])
        answer = bootstrap_mean(record)
        self.assertEqual(answer["estimate"], 1 / 3)
        for order in itertools.permutations(record["observed"]):
            self.assertEqual(bootstrap_mean(dict(record, observed=list(order))), answer)

    def test_json_decimal_tail_is_preserved_before_float_conversion(self):
        # All three tokens round to the same float. Only the middle equals 222/3125.
        tokens = ["0.07103999999999999999", "7.104e-2", "0.07104000000000000001"]
        self.assertEqual(len(set(map(float, tokens))), 1)
        prefix = (
            '{"sampling":"iid","resampling_unit":"observation",'
            '"observed":[-2.0,3,3,3,8],"alpha":'
        )
        lines = "".join(prefix + token + "}\n" for token in tokens)
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(lines)), patch("sys.stdout", output):
            self.assertEqual(main(), 0)
        answers = [json.loads(line)["result"] for line in output.getvalue().splitlines()]
        self.assertEqual(
            [answer["interval"] for answer in answers], [[0, 6], [1, 6], [1, 5]]
        )
        self.assertEqual(
            [Fraction(*answer["alpha_ratio"]) for answer in answers],
            [Fraction(token) for token in tokens],
        )

    def test_refuses_malformed_alpha_and_observations(self):
        for alpha in (
            True, "0.05", None, [], 0, 1, -1, math.nan, math.inf, Decimal("sNaN"),
            Decimal("1e-999999999"),
        ):
            with self.subTest(alpha=alpha):
                record = dict(self.base_record(), alpha=alpha)
                self.assert_refusal(record, "invalid_alpha", "alpha")
        for observed in ([], [1], [1, False], [None, 0], [math.nan, 1], [0, 10**400]):
            with self.subTest(observed=observed):
                record = dict(self.base_record(), observed=observed)
                self.assert_refusal(record, "invalid_observed", "observed")

    def test_reflection_preserves_both_observations_for_two_point_extreme_ranks(self):
        # At ranks 1 and 4 the endpoints simplify to (a + b) - b and (a + b) - a.
        for smaller, larger in ((1, 2**53), (-1, 2**54), (Decimal("1e-8"), Decimal("1e9"))):
            for order in ([smaller, larger], [larger, smaller]):
                answer = bootstrap_mean(dict(self.base_record(), observed=order))
                self.assertEqual(answer["quantile_ranks_one_based"], [1, 4])
                self.assertEqual(answer["interval"], [float(smaller), float(larger)])
                self.assertEqual(answer["interval"], answer["bootstrap_quantiles"])

    def test_exact_resampling_against_multinomial_counts(self):
        # Enumerate counts of each observation instead of ordered resamples.
        observations = [Decimal("-0.12"), 0.1, 2, 2, 5, Decimal("11.25")]
        values = list(map(Fraction, observations))
        size = len(values)
        estimate = sum(values) / size
        distribution = {}
        for indices in itertools.combinations_with_replacement(range(size), size):
            multiplicity = math.factorial(size) // math.prod(
                math.factorial(indices.count(i)) for i in range(size)
            )
            mean = sum(values[i] for i in indices) / size
            distribution[mean] = distribution.get(mean, 0) + multiplicity
        count = sum(distribution.values())
        self.assertEqual(count, size**size)

        def first_mean_reaching(probability):
            cumulative = 0
            for mean, weight in sorted(distribution.items()):
                cumulative += weight
                if Fraction(cumulative, count) >= probability:
                    return mean
            self.fail("probability outside the resampling distribution")

        for alpha in (Fraction(1, 20), Fraction(2, count), Fraction(1, 2)):
            result = bootstrap_mean(dict(self.base_record(), observed=observations, alpha=alpha))
            lower = first_mean_reaching(alpha / 2)
            upper = first_mean_reaching(1 - alpha / 2)
            self.assertEqual(result["bootstrap_quantiles"], [float(lower), float(upper)])
            self.assertEqual(result["interval"], [float(2*estimate - upper), float(2*estimate - lower)])
            self.assertEqual(result["bootstrap_distribution_mean"], float(estimate))

    def test_rescaling_preserves_standard_error_and_interval_without_intermediate_overflow(self):
        for scale in (1e-200, 1., 1e200):
            answer = bootstrap_mean(dict(self.base_record(), observed=[-scale, scale]))
            self.assertEqual(answer["interval"], [-scale, scale])
            self.assertAlmostEqual(answer["standard_error"] / scale, math.sqrt(.5), places=14)
        constant = bootstrap_mean(dict(self.base_record(), observed=[1e308, 1e308]))
        self.assertEqual(constant["interval"], [1e308, 1e308])
        self.assertEqual(constant["standard_error"], 0)

    def test_refuses_results_that_cannot_be_reported_as_distinct_finite_numbers(self):
        overflow = dict(self.base_record(), observed=[-1.7e308, -1.7e308, 1.7e308])
        self.assert_refusal(overflow, "numerical_overflow", "floating-point range")
        collapse = dict(self.base_record(), observed=[2**53, 2**53 + 1])
        self.assert_refusal(collapse, "numerical_resolution", "distinct bootstrap endpoints")
        tiny = dict(self.base_record(), observed=[0, math.ulp(0.)])
        self.assert_refusal(tiny, "numerical_resolution", "rounds to zero")
        for value in (Decimal("1e-999999999"), Decimal("1e-400")):
            self.assert_refusal(dict(self.base_record(), observed=[0, value]),
                                "invalid_observed", "observed")

    def test_refuses_unstated_iid_assumption(self):
        record = self.base_record()
        del record["sampling"]
        self.assert_refusal(record, "iid_not_established", "explicitly 'iid'")

    def test_refuses_dependent_sampling(self):
        record = self.base_record()
        record["sampling"] = "time_series"
        self.assert_refusal(record, "unsupported_dependence", "outside this conformance slice")

    def test_refuses_non_observation_resampling_unit(self):
        record = self.base_record()
        record["resampling_unit"] = "cluster"
        self.assert_refusal(record, "unsupported_resampling_unit", "observation-level")

    def test_refuses_unimplemented_interval(self):
        record = self.base_record()
        record["interval"] = "percentile"
        self.assert_refusal(record, "unsupported_interval", "basic_bootstrap")

    def test_refuses_large_exact_state_space(self):
        record = self.base_record()
        record["observed"] = list(range(7))
        self.assert_refusal(record, "exact_state_space_limit", "823543 resamples")
        record["observed"] = list(range(2000))
        self.assert_refusal(record, "exact_state_space_limit", "limit is 100000")


if __name__ == "__main__":
    unittest.main()
