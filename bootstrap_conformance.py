#!/usr/bin/env python3
"""Small exact ordinary-bootstrap reference for conformance testing.

Method boundary: Larry Wasserman, All of Statistics, chapter 8, and
"Bootstrapping and Subsampling: Part I" (Normal Deviate, 2013-01-19).
This is original code; it does not copy source prose.
"""

from __future__ import annotations

import itertools
import json
import math
import sys
from decimal import Context, Decimal, InvalidOperation, localcontext
from fractions import Fraction
from typing import Any


MAX_EXACT_RESAMPLES = 100_000


class BootstrapInputError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def _finite_numbers(xs: Any, name: str) -> list[Fraction]:
    if not isinstance(xs, list) or len(xs) < 2:
        raise BootstrapInputError(
            "invalid_observed", f"{name} must be an array with at least two numbers"
        )
    out = []
    for x in xs:
        if isinstance(x, bool) or not isinstance(x, (int, float, Decimal)):
            raise BootstrapInputError(
                "invalid_observed", f"{name} must contain only numbers"
            )
        try:
            value = float(x)
        except (OverflowError, ValueError) as exc:
            raise BootstrapInputError(
                "invalid_observed", f"{name} must be representable as finite numbers"
            ) from exc
        if not math.isfinite(value):
            raise BootstrapInputError(
                "invalid_observed", f"{name} must contain only finite numbers"
            )
        if isinstance(x, Decimal) and x.as_tuple().exponent < -4_000:
            raise BootstrapInputError("invalid_observed", f"{name} exceeds 4000 decimal places")
        if x and not value:
            raise BootstrapInputError("invalid_observed", f"{name} underflows floating-point range")
        out.append(Fraction(x) if x else Fraction(0))
    return out


def _exact_alpha(value: Any) -> Fraction:
    """Preserve the supplied number, including the exact bits of a float."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float, Decimal, Fraction))
        or (isinstance(value, Decimal) and not value.is_finite())
        or not 0 < value < 1
    ):
        raise BootstrapInputError(
            "invalid_alpha", "alpha must be a number between zero and one"
        )
    # Bound expansion of short JSON tokens such as 1e-999999999 into integers.
    if isinstance(value, Decimal) and value.as_tuple().exponent < -4_000:
        raise BootstrapInputError("invalid_alpha", "alpha exceeds 4000 decimal places")
    return Fraction(value)


def _inverse_ecdf_ranks(alpha: Fraction, resample_count: int) -> tuple[int, int]:
    """One-based first ranks reaching each tail probability, including ties."""
    lower_tail = alpha / 2
    return (
        math.ceil(resample_count * lower_tail),
        math.ceil(resample_count * (1 - lower_tail)),
    )


def _resample_count(sample_size: int) -> int:
    # Beyond this point even 2**sample_size exceeds the limit. Avoid
    # constructing and formatting a huge integer just to reject the request.
    if sample_size > MAX_EXACT_RESAMPLES.bit_length():
        required = f"{sample_size}^{sample_size}"
    else:
        count = sample_size ** sample_size
        if count <= MAX_EXACT_RESAMPLES:
            return count
        required = str(count)
    raise BootstrapInputError(
        "exact_state_space_limit",
        f"exact bootstrap would require {required} resamples; "
        f"limit is {MAX_EXACT_RESAMPLES}; this reference refuses rather than "
        "silently switching to Monte Carlo",
    )


def _as_float(value: Fraction | Decimal) -> float:
    try:
        rounded = float(value)
    except OverflowError as exc:
        raise BootstrapInputError(
            "numerical_overflow", "bootstrap result exceeded floating-point range"
        ) from exc
    if not math.isfinite(rounded):
        raise BootstrapInputError(
            "numerical_overflow", "bootstrap result exceeded floating-point range"
        )
    if value and rounded == 0:
        raise BootstrapInputError("numerical_resolution", "nonzero bootstrap result rounds to zero")
    return rounded


def _report_pair(lower: int, upper: int, denominator: int) -> list[float]:
    endpoints = [_as_float(Fraction(value, denominator)) for value in (lower, upper)]
    if lower < upper and endpoints[0] == endpoints[1]:
        raise BootstrapInputError(
            "numerical_resolution", "distinct bootstrap endpoints round to the same number"
        )
    return endpoints


def _enumerate_means(observed, lower_rank, upper_rank):
    # Every resample has the same denominator. Rank the integer totals and
    # reflect them before rounding, so 2 * mean - upper cannot lose a small term.
    size = len(observed)
    scale = math.lcm(*(value.denominator for value in observed))
    numerators = [value.numerator * (scale // value.denominator) for value in observed]
    denominator = size * scale
    total = sum(numerators)
    ordered = sorted(map(sum, itertools.product(numerators, repeat=size)))
    lower, upper = ordered[lower_rank - 1], ordered[upper_rank - 1]
    # For the exhaustive IID distribution, its mean equals the observed mean.
    # Taking the square root before conversion avoids underflow of the variance.
    squared_deviations = sum((value - total) ** 2 for value in ordered)
    with localcontext(Context(prec=40)):
        standard_error = (Decimal(squared_deviations) / len(ordered)).sqrt() / denominator
    return {
        "estimate": _as_float(Fraction(total, denominator)),
        "bootstrap_distribution_mean": _as_float(Fraction(sum(ordered), denominator * len(ordered))),
        "standard_error": _as_float(standard_error),
        "bootstrap_quantiles": _report_pair(lower, upper, denominator),
        "interval": _report_pair(2 * total - upper, 2 * total - lower, denominator),
    }


def bootstrap_mean(record: Any) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise BootstrapInputError("invalid_input", "input must be a JSON object")

    observed = _finite_numbers(record.get("observed"), "observed")

    sampling = record.get("sampling")
    if sampling is None:
        raise BootstrapInputError(
            "iid_not_established", "sampling must be explicitly 'iid'"
        )
    if sampling != "iid":
        raise BootstrapInputError(
            "unsupported_dependence",
            "dependent, clustered, and time-series resampling are outside this conformance slice",
        )

    resampling_unit = record.get("resampling_unit")
    if resampling_unit is None:
        raise BootstrapInputError(
            "resampling_unit_not_established",
            "resampling_unit must be explicitly 'observation'",
        )
    if resampling_unit != "observation":
        raise BootstrapInputError(
            "unsupported_resampling_unit",
            "only observation-level resampling is implemented",
        )

    if record.get("estimator", "mean") != "mean":
        raise BootstrapInputError(
            "unsupported_estimator", "only estimator='mean' is implemented"
        )
    if record.get("interval", "basic_bootstrap") != "basic_bootstrap":
        raise BootstrapInputError(
            "unsupported_interval", "only interval='basic_bootstrap' is implemented"
        )
    if record.get("mode", "exact") != "exact":
        raise BootstrapInputError("unsupported_mode", "only mode='exact' is implemented")
    if "weights" in record:
        raise BootstrapInputError(
            "unsupported_weights", "weighted observations are outside this conformance slice"
        )

    alpha = _exact_alpha(record.get("alpha", Fraction(1, 20)))

    n = len(observed)
    resample_count = _resample_count(n)
    lower_rank, upper_rank = _inverse_ecdf_ranks(alpha, resample_count)

    return {
        "test": "bootstrap_mean",
        "target": "population_mean",
        **_enumerate_means(observed, lower_rank, upper_rank),
        "alpha": float(alpha),
        "alpha_ratio": [alpha.numerator, alpha.denominator],
        "confidence_level": float(1 - alpha),
        "interval_method": "basic_bootstrap",
        "quantile_ranks_one_based": [lower_rank, upper_rank],
        "quantile_rule": "inverse_empirical_cdf_no_interpolation",
        "resampling": {
            "source": "empirical_distribution",
            "sample_size": n,
            "replacement": True,
            "mode": "exact",
            "resamples": resample_count,
        },
        "assumptions": [
            "iid_observations",
            "observation_is_resampling_unit",
            "scalar_arithmetic_mean",
        ],
        "monte_carlo_error": False,
        "guaranteed_valid_coverage": False,
    }


def main() -> int:
    failed = False
    for line_number, line in enumerate(sys.stdin, 1):
        if not line.strip():
            continue
        try:
            result = bootstrap_mean(json.loads(line, parse_float=Decimal))
            print(json.dumps({"ok": True, "result": result}, separators=(",", ":")))
        except BootstrapInputError as exc:
            failed = True
            print(
                json.dumps(
                    {
                        "ok": False,
                        "line": line_number,
                        "reason": exc.code,
                        "error": str(exc),
                    },
                    separators=(",", ":"),
                )
            )
        except (json.JSONDecodeError, InvalidOperation, TypeError, ValueError) as exc:
            failed = True
            print(
                json.dumps(
                    {
                        "ok": False,
                        "line": line_number,
                        "reason": "invalid_input",
                        "error": str(exc),
                    },
                    separators=(",", ":"),
                )
            )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
