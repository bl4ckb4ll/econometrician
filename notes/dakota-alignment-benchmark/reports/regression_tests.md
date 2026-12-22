# Regression and invariant tests

The suite is designed to fail if the benchmark silently changes a convention or erases a known failure mode.

Current checks:

- nominal steering-angle and caster-multiplier recomputation;
- ideal Ackermann reference angles under the recovered nominal geometry;
- nonlinear sensitivity of the multiplier to bounded steering-angle error;
- `epsilon_i^2=0` in both explicit epsilon algebras;
- distinct mixed-epsilon behavior between the two algebras;
- refusal to accept an unspecified epsilon algebra;
- correlated covariance propagation versus naive RSS;
- preservation of named shared/systematic loadings;
- separation of interval and symbolic propagation;
- 14×26 Jacobian dimensions and labels;
- hybrid analytic/numerical Jacobian agreement with an all-finite-difference calculation;
- structural nullity of the large inverse problem;
- exact calibration-column dependencies;
- nearest-curve `1-r*kappa` formula;
- refusal to invert the nearest-curve singular denominator;
- recovered sweep second derivative;
- refusal to invent a project-specific curvature Jacobian;
- source-manifest hash/size/source-ID integrity;
- evidence-ledger source-reference and category integrity;
- preservation of named unresolved discrepancies;
- fixed rear-looking-forward cam-rotation convention;
- benchmark refusal to claim unrecovered full-physical Jacobian, truck curvature, curvature Jacobian, or epsilon mixed-product rule.

At package build time: **22 tests passed**.

## Reproducing the three numerical regressions

[Coordinate order](https://github.com/bl4ckb4ll/econometrician/issues/102),
[interval feasibility](https://github.com/bl4ckb4ll/econometrician/issues/103)
and [bootstrap ranks](https://github.com/bl4ckb4ll/econometrician/issues/104)
all reproduced at [55f4663](https://github.com/bl4ckb4ll/econometrician/commit/55f46634c72ff9669d46eb711b55839f7c0b8941).
The original 17 root and 22 benchmark tests passed on that revision.

Run the existing Python compatibility suites from a repository checkout.
The reference environment uses CPython 3.12, NumPy 2.3.5, SciPy 1.17.0
and pytest 9.2.0. The root suite needs only the standard library.

```sh
python3 -m unittest -v
python3 -m pytest -q notes/dakota-alignment-benchmark
```

| Suite | Independent checks |
| --- | --- |
| [Uncertainty](../tests/test_uncertainty.py) | Hand calculations for a correlated three-coordinate sum and chained projection. Independently permute each source and the Jacobian columns. Repeat with interval, shared and symbolic rows. Check incompatible identities, units and malformed matrices. |
| [Inverse](../tests/test_curvature_inverse.py) | Check each original observation against each endpoint vector. Corrupt individual solver results. Enumerate planar vertices with rational determinants for 200 seeded problems in a square. Solve each before and after reversing rows and independently rescaling them by powers of two. |
| [Bootstrap](../../../test_bootstrap_conformance.py) | Check the defining inequality `(rank - 1)/count < probability <= rank/count` around every interior two-tail rank boundary for sample sizes two through four. Separate decimal JSON from binary floating-point input and check both reflected endpoints with ties. |

At the reported five-observation boundary, the exact input matters even
when three decimal strings print as the same binary64 value.

| Significance level | One-based ranks | Basic interval |
| --- | --- | --- |
| Just below 222/3125 | 111, 3015 | [0, 6] |
| Exactly 222/3125 | 111, 3014 | [1, 6] |
| Just above 222/3125 | 112, 3014 | [1, 5] |

These are synthetic checks. The benchmark makes no new claim about a
physical adjustment, independence of steering commands or coverage.

## Which checks can live in Idriç or Walnut Burgundy?

This is a source comparison. No upstream compiler or library is required
or presumed to have checked a runtime observation.

- Idriç [indexes vector and covector samples by a named space](https://github.com/isomorphisms/Idric/blob/5601ad395c852602f680c953903ddfb019b6ae7f/_/examples/unified-higher-mathematics/MathematicalSpaces.idric#L159-L178).
  [Contraction](https://github.com/isomorphisms/Idric/blob/5601ad395c852602f680c953903ddfb019b6ae7f/_/examples/unified-higher-mathematics/MathematicalSpaces.idric#L253-L265)
  then requires the same space even for equal-length inputs. This could
  enforce a fixed Jacobian domain once the observations have been decoded.
  Runtime sweep identities, bijections and unit conversions still need
  checking at intake. The [earlier Dakota work](https://github.com/bl4ckb4ll/econometrician/blob/8a1cbd13e1810773e72da61cb057c9bdb7de48db/notes/dakota-alignment-benchmark/src/dakota_benchmark/uncertainty.py)
  distinguishes generation, adjustment state, side, sweep and approach.
  Include those distinctions in the ID when applicable, along with position.
- [Idriç quantities](https://github.com/isomorphisms/Idric/blob/5601ad395c852602f680c953903ddfb019b6ae7f/_/examples/units-time-intervals/UnitsTimeIntervals.idric#L109-L121) can enforce equal dimensions.
  The example's length, mass and time indices alone cannot distinguish degrees
  from radians. Its [left-open, right-closed rational interval](https://github.com/isomorphisms/Idric/blob/5601ad395c852602f680c953903ddfb019b6ae7f/_/examples/units-time-intervals/UnitsTimeIntervals.idric#L323-L355)
  expresses exactly the rank check above with positive denominators.
- Walnut Burgundy's [Strang design note](https://github.com/walnut-burgundy/strang/blob/a8fe21b694d0385c621b0fb07aa3f3411252fd0e/notes/type-directed-numerical-linear-algebra.md#L207-L223)
  preserves permutations explicitly. The [rational dot product in Subriemannian](https://github.com/walnut-burgundy/subriemannian/blob/734f3dbd8053885faf6fc5bdef27ce632cbaec73/examples/autogenerated/subriemannian/Objects.idric#L198-L221)
  operates on three-dimensional points. Neither provides a general validator
  for a labeled array or an arbitrary-dimensional solver certificate.
  [Reify's coupled change](https://github.com/walnut-burgundy/reify/blob/c57743d86467bb4464838078e2ac3423053b2352/examples/autogenerated/arm-target/Retarget.idric#L71-L85)
  illustrates applying one change to related records. Here the same scale
  must apply to a whole observation row, center and radius.

The live entry points therefore check [axes and units](uncertainty_spec.md),
[feasibility and solver evidence](inverse_uncertainty.md) and
[exact ranks](../../../README.md#wasserman-bootstrap-conformance-slice)
where the inputs arrive.

## Archive reproduction

The public [archive receipt](../../dakota-caster-recheck/verification.json)
distinguishes the compact stored JSON from the original pretty-printed
output. The reproduction test checks the script and the byte digests of
both archived serializations. It also requires a recognized fresh replay
digest and compares every field of all 22 fits.

The same script and packages produced [different](https://github.com/bl4ckb4ll/econometrician/actions/runs/50953177617/job/157297329460)
[replays](https://github.com/bl4ckb4ll/econometrician/actions/runs/50949998476)
on two runners. On an x86-64 host supporting both instruction sets, with
NumPy 2.3.5, SciPy 1.17.0 and one OpenBLAS thread, SkylakeX with native
NumPy reproduced the original digest. Haswell with
`NPY_DISABLE_CPU_FEATURES=AVX512F` reproduced the second digest
(`57a7e66c…`). This experiment isolates CPU dispatch as sufficient to
explain the difference. It does not establish either runner's CPU model.

Inputs, inclusion masks and convergence flags matched exactly. The largest
change in the caster-related coefficient was 2.30 × 10⁻⁸ degrees and the
outer iteration count varied by up to three. The test bounds these and
the other derived fields independently. A new digest fails the replay
even if it meets every numerical bound. These bounds concern software
reproduction only. They do not measure the truck's uncertainty.
