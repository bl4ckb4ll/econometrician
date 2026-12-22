# Uncertainty taxonomy and representation

The benchmark keeps uncertainty kinds distinct. `src/dakota_benchmark/uncertainty.py` implements the first-order containers; it does not coerce them into one scalar error bar.

## Coordinate identity and order

`Axis(labels, units)` pairs each unique coordinate ID with a unit. Use the
same ID across serializations. Include the sweep, side, position and quantity
when they distinguish readings, for example `s1/driver/0/camber` and
`s2/driver/0/camber`. Repeated readings at the same setting need separate
IDs. The caller establishes these identities from the record. A disputed
assignment to a steering position remains unresolved.

The former bare label tuples are insufficient. Supply an axis on each part
and declare both axes at the call to `propagate_linear`. For the candidate
Jacobian, `Axis(model.state_names, model.state_units)` gives the column order
from `measurement_model.ModelSpec`. The model observation names and units give
the row order within a single sweep. Qualify the names by sweep if combining
records. Use `dimensionless` for a dimensionless quantity. Unit names must
match exactly. Convert the numbers and their units together before calling.

Numerical arrays must contain finite real values representable in binary64.
For example, an integer `2**53 + 1` would round to `2**53` and can destroy
a contradiction. The conversion rejects such inputs. It cannot recover a
distinction already erased in an array supplied by the caller.
Masked arrays are rejected, including individual masked rows inside a list.
This prevents a missing observation's stored placeholder from entering a sum.

For example, these two synthetic independent sources use opposite orders.

```python
import numpy as np
from dakota_benchmark.uncertainty import (
    Axis, CovarianceUncertainty, combine_independent_covariances, propagate_linear,
)

wheel_ids = ("s1/driver/0/camber", "s1/passenger/0/camber")
wheels = Axis(wheel_ids, ("deg", "deg"))
reverse = Axis(wheel_ids[::-1], ("deg", "deg"))
driver = Axis((wheel_ids[0],), ("deg",))
parts = [CovarianceUncertainty(np.diag([1, 9]), wheels, "A"),
         CovarianceUncertainty(np.diag([4, 16]), reverse, "B")]
total = combine_independent_covariances(parts, axis=wheels)  # diag(17, 13)
out = propagate_linear([[1, 0]], input_axis=wheels, output_axis=driver,
                       covariance_parts=parts)
assert out.covariance_parts[1].axis == driver
assert out.covariance_parts[1].covariance.item() == 16
```

The sum is an array in the requested order. Each projected part carries its
own output axis and original provenance into the next operation. Matrix entry
`J[i,j]` uses output unit `i` per input unit `j`. Covariance entry `[i,j]`
uses the product of coordinate units. A covariance shares one axis across
both dimensions. An interval shares one axis across center and radius. If
these arrive separately, first align them using
`source_axis.indices_for(target_axis)`.

For shared and symbolic parts, `.axis` names the state rows. The loading
columns and both latent covariance dimensions share `.latent_axis`. The
symbolic columns use `.epsilon_axis`. These column identities survive each
projection. A change of state order leaves their order alone. Feasible-region
and model notes pass through as annotations without a geometric transform.

Products use binary64 with compensated summation over each coordinate or
source list. This keeps small terms in sums such as `1e16 + 1 - 1e16`
when the order changes. Multiplication still rounds.

## Numerical stochastic uncertainty

Use a covariance only when a numerical stochastic interpretation is justified. The old script's `sigma_gamma=0.25°` and `sigma_alpha=15°` are **illustrative assumptions explicitly labeled as such in the source**, not empirical Dakota tolerances. They are retained as model-history evidence, not promoted into the benchmark's measured covariance.

For a justified numerical covariance `Sigma_x`, first-order propagation is

`Sigma_y ≈ J Sigma_x J^T`.

This operation is valid only for the numerical covariance component and only near a linearization point where the model and error interpretation are adequate.

Both propagation and addition validate the supplied matrices, including
latent covariance, before using them. Negative variances fail. A zero
variance requires an exactly zero row and column. To check symmetry and
positive semidefiniteness in mixed units, divide each positive-variance row
and column by its own standard deviation. On this dimensionless matrix the
allowed entrywise asymmetry and negative eigenvalue magnitude are each
`16 × matrix dimension × binary64 machine epsilon`. The eigenvalue check
uses the symmetric average. Singular covariances are allowed. A failed
check raises an error without clipping the variance. These tolerances
describe numerical roundoff only.

## Shared and correlated uncertainty

A shared source is represented by loadings `L` from latent errors `u` into the state. If `Cov(u)=S`, its numerical covariance contribution is `L S L^T`, but the benchmark also retains the source label and loading. This prevents repeated observations from pretending a common level zero or steering calibration is independent row noise.

Cross-correlation belongs in a joint covariance. Ordinary root-sum-of-squares is used only after independence has been asserted, never inferred from separate files or repeated readings.

## Bounded uncertainty

A bound remains a bound. For a first-order interval box with state radii `r`, the conservative output box radius is `|J| r`. This is not a probability statement.

Examples in this record include dictated ranges such as straight passenger `+1.125° to +1.25°`, driver full-right `−6° to −6.5°`, and several Sep12 row ranges.

## Feasible-set / geometric uncertainty

Some uncertainty is a region defined by equations and inequalities. It should be represented by constraints, not independent per-coordinate error bars. Examples include uncertain steering geometry, normalized eccentric position plus unknown clock phase, and inverse images `f^{-1}(Y)`.

## Model uncertainty

Uncertainty about the physical map is not measurement noise. The working eccentric map

`delta camber ≈ -1.3 u_front - 0.7 u_rear`

`delta caster ≈ -1.0 u_front + 1.0 u_rear`

is an uncalibrated model. Its coefficient uncertainty is model uncertainty until actual before/after cam moves calibrate it.

Likewise, ideal Ackermann geometry is a model choice, not a measurement of the Dakota rack/tires/compliance.

## Symbolic epsilon uncertainty

Unknown tolerance without a justified magnitude is represented symbolically. A term such as

`x + epsilon[level_zero] + epsilon[unresolved_steering]`

records the existence and provenance of uncertainty without inventing a variance or interval. Distinct epsilon labels are not ordered.

## Mixed representations

Forward propagation returns separate components:

- covariance parts;
- shared/systematic parts;
- interval parts;
- symbolic epsilon coefficient maps;
- feasible-region constraints;
- model-uncertainty notes.

They are not collapsed into a single `±sigma` by the library.
