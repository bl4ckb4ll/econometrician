# Inverse uncertainty

The benchmark uses “inverse uncertainty” in the broad inverse-problem sense:

Given an uncertain observation set `Y`, determine the state set compatible with it, `f^{-1}(Y)`.

It does not define inverse error bars as `1/sigma` or assume a precision matrix `Sigma^{-1}` unless a separate statistical model justifies that operation.

## Linearized tools

`src/dakota_benchmark/inverse.py` provides:

- singular-value/rank/nullity diagnostics;
- a pseudoinverse solution that returns the nullspace and says whether the solution is unique;
- coordinate-wise interval feasibility for `|J x - y_center| <= y_radius` using linear programming.

The pseudoinverse routine labels its output `minimum_norm_dx`; it never labels an underdetermined result “the inferred state.”

## Linear interval contract

The feasible set is the intersection of **all** closed observation slabs
and the optional state box. Each lower or upper endpoint is the extremum
of one coordinate over this same set. The two vectors of extrema need
not themselves be feasible states.

`inverse_interval_bounds(J, readings, state_axis=states, observation_axis=rows)`
accepts an [IntervalUncertainty with its own axis](uncertainty_spec.md).
Its center and radius move together into the Jacobian's row order after
identity and unit checks. Columns, state bounds and returned witnesses use
`states` order. Each coefficient has units of its row per unit of its column.
The compatibility call `inverse_interval_bounds(J, center, radius)` declares
one positional system with row and column indices local to the call. It
cannot check physical labels. Keep this form for co-ordered numerical inputs.
Supplying only part of a named system fails.

Each state coordinate takes a `(lower, upper)` pair with `None` for a missing
side. Omitted bounds leave every coordinate free. A malformed matrix, a
negative radius, an infinite endpoint or a reversed pair raises `ValueError`.

### Reading the result

| `status` | Evidence and returned endpoints |
| --- | --- |
| `bounded` | Every finite extremum has a checked witness and optimality certificate. |
| `unbounded` | A feasible point exists and each missing endpoint has a verified improving direction. Other finite endpoints remain available. |
| `infeasible` | A zero row excludes zero, or all solves report infeasibility and a nonnegative combination of inequalities proves a contradiction. All endpoints are withheld. |
| `numerical_uncertainty` | Conflicting solver claims, arithmetic failure or a failed certificate. All endpoints are withheld and `reason` gives the failed check. |

`solver_status[j]` records the raw lower and upper HiGHS codes for coordinate
`j`. An impossible zero row returns its original index before any solves.
For finite endpoints, `lower_witness[j]` and `upper_witness[j]` are the
optimizer's complete floating-point vectors. Inspect `status` before
interpreting any `None`.

### Why a change of units cannot silently drop a reading

Multiply a row's coefficients, center and radius by the same positive
factor. Dividing both inequalities by that row's largest absolute
coefficient cancels the factor. `row_scales` records those maxima in
observation order. A zero row is handled by testing whether the original
interval contains zero. A compatible zero row imposes no restriction.

HiGHS searches in binary64. The verifier uses exact ratios of the supplied
binary64 inputs, including the sums and differences forming the two limits.
For each original inequality `a x <= b`, including the state limits, the
returned floating-point witness must satisfy it to within
`2^-45 (abs(b) + sum(abs(a_i x_i)))`. This is a rounding allowance with
the row's units. It adds no fixed absolute tolerance to a small reading.

The verifier also requires a feasible point in exact arithmetic. If needed
it solves the proposed binding equalities for a correction using rational
elimination and checks every inequality again. For a minimization, a
nonnegative combination of binding normals must equal the negative
objective vector. The implied optimum must agree with the candidate and
the reported objective to relative tolerance `1e-12`. Thus a feasible
interior point cannot stand in for an endpoint.

To verify emptiness, a second linear program proposes nonnegative weights
whose combined normal is zero and whose combined limit is strictly negative.
For an unbounded direction the homogeneous inequalities must hold and the
objective must decrease along the direction. A failed check leaves the
answer uncertain. This conservative test can withhold results in nearly
degenerate systems. Finite reported endpoints are floating-point estimates,
not outward-rounded enclosures. These checks target small benchmark systems.

## Dakota consequence

For the 14×26 candidate Jacobian, nullity is 12 at the diagnostic reference. Therefore no unique linearized inverse exists. Even the smaller coefficient/geometry/calibration model has exact and near dependencies. A narrow inverse error bar produced by blindly inverting a square submatrix would be a property of the chosen submatrix/regularizer, not evidence that the suspension state is identified.

## Nonlinear and branch issues

The real inverse must eventually account for:

- eccentric periodicity/clock phase;
- steering geometry and actual road-wheel angles;
- suspension constraints;
- settling/hysteresis state;
- multiple possible physical states producing similar camber sweeps;
- bounds and witness marks;
- symbolic unresolved tolerances.

Those effects make the natural object a constrained feasible set or collection of branches, not necessarily an ellipsoid.
