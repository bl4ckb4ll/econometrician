"""First-order uncertainty components on explicitly named, unit-bearing axes."""
from __future__ import annotations
from collections.abc import Sequence
from dataclasses import dataclass, field
import math
from numbers import Integral, Real
import numpy as np


@dataclass(frozen=True)
class Axis:
    """Ordered unique coordinate IDs and the unit of each coordinate."""
    labels: tuple[str, ...]
    units: tuple[str, ...]

    def __post_init__(self):
        for name, values in (("labels", self.labels), ("units", self.units)):
            if not isinstance(values, (tuple, list)) or not values or any(
                not isinstance(value, str) or not value or value != value.strip()
                for value in values
            ):
                raise ValueError(f"axis {name} must be a nonempty sequence of nonblank names")
            object.__setattr__(self, name, tuple(values))
        if len(self.units) != len(self.labels):
            raise ValueError("each coordinate label requires one unit")
        if len(set(self.labels)) != len(self.labels):
            raise ValueError("duplicate coordinate label")

    def __len__(self):
        return len(self.labels)

    def indices_for(self, target: Axis) -> list[int]:
        """Indices into this axis, in target order. Never infer unit conversions."""
        _require_axis(target, "target")
        positions = {label: index for index, label in enumerate(self.labels)}
        mismatch = positions.keys() ^ set(target.labels)
        if mismatch:
            raise ValueError(f"coordinate labels differ: {sorted(mismatch)}")
        order = [positions[label] for label in target.labels]
        for index, required_unit in zip(order, target.units):
            if self.units[index] != required_unit:
                raise ValueError(f"unit mismatch for {self.labels[index]}: "
                                 f"{self.units[index]} vs {required_unit}")
        return order


def _require_axis(axis, name):
    if not isinstance(axis, Axis):
        raise ValueError(f"{name} requires an Axis with coordinate labels and units")


def _same_value(original, converted):
    # Direct comparison with a NumPy float can round an integer a second time.
    if isinstance(original, Integral):
        return int(original) == int(converted)
    return original == float(converted)


def reject_masked_values(values, name: str) -> None:
    """NumPy can expose the hidden data in masked rows during array assembly."""
    pending = [values]
    visited = set()
    while pending:
        item = pending.pop()
        if np.ma.isMaskedArray(item):
            raise ValueError(f"{name} cannot contain a masked array")
        if id(item) in visited:
            continue
        if isinstance(item, np.ndarray) and item.dtype.kind == "O":
            pending.extend(item.flat)
        elif isinstance(item, Sequence) and not isinstance(item, (str, bytes, bytearray)):
            pending.extend(item)
        else:
            continue
        visited.add(id(item))


def finite_array(values, name: str, shape: tuple[int, ...] | None = None) -> np.ndarray:
    """Reject malformed numeric input before a NumPy cast can discard information."""
    reject_masked_values(values, name)
    # Preserve mixed lists such as [True, 2] until individual types are checked.
    raw = values if isinstance(values, np.ndarray) else np.asarray(values, dtype=object)
    if shape is not None and raw.shape != shape:
        raise ValueError(f"{name} expected shape {shape}, got {raw.shape}")
    if raw.dtype.kind not in "iuf" and (raw.dtype.kind != "O" or any(
        not isinstance(value, Real) or isinstance(value, (bool, np.timedelta64))
        for value in raw.flat
    )):
        raise ValueError(f"{name} requires real numbers")
    try:
        with np.errstate(over="raise", under="raise"):
            result = np.asarray(raw, dtype=float)
    except (OverflowError, FloatingPointError) as error:
        raise ValueError(f"{name} outside numerical range") from error
    if not np.all(np.isfinite(result)):
        raise ValueError(f"{name} requires finite values")
    if raw.dtype.kind in "iuO" or raw.dtype.itemsize > 8:
        if not all(_same_value(before, after) for before, after in zip(raw.flat, result.flat)):
            raise ValueError(f"{name} cannot be represented exactly in binary64")
    return result


class _StatePart:
    axis: Axis
    provenance: str

    @property
    def labels(self):
        return self.axis.labels

    @property
    def units(self):
        return self.axis.units

    def indices_for(self, target: Axis):
        _require_axis(self.axis, self.provenance)
        try:
            return self.axis.indices_for(target)
        except ValueError as error:
            raise ValueError(f"{self.provenance}: {error}") from error


@dataclass(frozen=True)
class CovarianceUncertainty(_StatePart):
    covariance: np.ndarray
    axis: Axis  # both axes
    provenance: str

    def covariance_in(self, target: Axis):
        order = self.indices_for(target)
        matrix = _checked_covariance(self.covariance, len(target), self.provenance)
        return matrix[np.ix_(order, order)]


@dataclass(frozen=True)
class LatentSystematic(_StatePart):
    """Shared/correlated source represented by state loadings times latent errors."""
    loadings: np.ndarray  # state_dim x latent_dim
    latent_covariance: np.ndarray
    axis: Axis
    latent_axis: Axis  # loading columns and both axes of latent_covariance
    provenance: str


@dataclass(frozen=True)
class IntervalUncertainty(_StatePart):
    center: np.ndarray
    radius: np.ndarray
    axis: Axis
    provenance: str


@dataclass(frozen=True)
class SymbolicUncertainty(_StatePart):
    coefficients: np.ndarray  # state_dim x epsilon_dim
    axis: Axis
    epsilon_axis: Axis
    provenance: str

    @property
    def epsilon_labels(self):
        return self.epsilon_axis.labels


@dataclass(frozen=True)
class FeasibleRegion:
    description: str
    constraints: tuple[str, ...]
    provenance: str


@dataclass(frozen=True)
class ModelUncertainty:
    description: str
    provenance: str


@dataclass
class ForwardUncertainty:
    input_axis: Axis
    output_axis: Axis
    covariance_parts: list[CovarianceUncertainty] = field(default_factory=list)
    systematic_parts: list[LatentSystematic] = field(default_factory=list)
    interval_parts: list[IntervalUncertainty] = field(default_factory=list)
    symbolic_parts: list[SymbolicUncertainty] = field(default_factory=list)
    feasible_regions: list[FeasibleRegion] = field(default_factory=list)
    model_uncertainty: list[ModelUncertainty] = field(default_factory=list)


def _checked_covariance(values, size, source):
    matrix = finite_array(values, f"{source} covariance", (size, size))
    variances = matrix.diagonal()
    if np.any(variances < 0):
        raise ValueError(f"{source}: negative variance")
    zero = variances == 0
    if np.any(matrix[zero, :]) or np.any(matrix[:, zero]):
        raise ValueError(f"{source}: nonzero covariance with zero variance")

    # Normalize each coordinate separately. A large variance on one coordinate
    # must not hide invalid covariance in a different pair after a unit change.
    scales = np.sqrt(variances)
    scales[zero] = 1  # these rows and columns are already identically zero
    with np.errstate(over="ignore"):
        normalized = matrix / scales[:, None] / scales[None, :]
    tolerance = 16 * size * np.finfo(float).eps
    if np.max(np.abs(normalized)) > 1 + tolerance:
        raise ValueError(f"{source}: covariance is not positive semidefinite")
    if np.max(np.abs(normalized - normalized.T)) > tolerance:
        raise ValueError(f"{source}: covariance is not symmetric")
    if np.linalg.eigvalsh((normalized + normalized.T) / 2)[0] < -tolerance:
        raise ValueError(f"{source}: covariance is not positive semidefinite")
    # Average only roundoff-sized asymmetry. Never clip a negative variance.
    return matrix + (matrix.T - matrix) / 2


def _multiply(left, right, source):
    # Ordinary dot products can return 0 or 1 for the *same* labeled sum
    # 1e16 + 1 - 1e16. Compensate each short benchmark contraction.
    columns = right.reshape(len(right), -1).T
    try:
        with np.errstate(over="raise", invalid="raise", under="raise"):
            products = [[math.fsum(row * column) for column in columns] for row in left]
    except ArithmeticError as error:
        raise ValueError(f"{source}: projection outside numerical range") from error
    return np.array(products).reshape((len(left),) + right.shape[1:])


def propagate_linear(
    J: np.ndarray,
    *,
    input_axis: Axis,
    output_axis: Axis,
    covariance_parts: list[CovarianceUncertainty] | None = None,
    systematic_parts: list[LatentSystematic] | None = None,
    interval_parts: list[IntervalUncertainty] | None = None,
    symbolic_parts: list[SymbolicUncertainty] | None = None,
    feasible_regions: list[FeasibleRegion] | None = None,
    model_uncertainty: list[ModelUncertainty] | None = None,
) -> ForwardUncertainty:
    """J rows use output_axis, columns use input_axis. Each source owns its order."""
    _require_axis(input_axis, "Jacobian input")
    _require_axis(output_axis, "Jacobian output")
    J = finite_array(J, "Jacobian", (len(output_axis), len(input_axis)))
    out = ForwardUncertainty(input_axis, output_axis)
    for part in covariance_parts or []:
        source = part.provenance
        covariance = part.covariance_in(input_axis)
        projected = _multiply(_multiply(J, covariance, source), J.T, source)
        out.covariance_parts.append(CovarianceUncertainty(
            _checked_covariance(projected, len(output_axis), source), output_axis, source
        ))
    for part in systematic_parts or []:
        source = part.provenance
        order = part.indices_for(input_axis)
        _require_axis(part.latent_axis, f"{source} latent sources")
        shape = (len(input_axis), len(part.latent_axis))
        loadings = finite_array(part.loadings, f"{source} loadings", shape)
        latent = _checked_covariance(part.latent_covariance, len(part.latent_axis), source)
        out.systematic_parts.append(LatentSystematic(
            _multiply(J, loadings[order], source), latent, output_axis, part.latent_axis, source
        ))
    for part in interval_parts or []:
        source = part.provenance
        order = part.indices_for(input_axis)
        center = finite_array(part.center, f"{source} center", (len(input_axis),))
        radius = finite_array(part.radius, f"{source} radius", (len(input_axis),))
        if np.any(radius < 0):
            raise ValueError(f"{source}: negative interval radius")
        out.interval_parts.append(IntervalUncertainty(
            _multiply(J, center[order], source), _multiply(np.abs(J), radius[order], source),
            output_axis, source
        ))
    for part in symbolic_parts or []:
        source = part.provenance
        order = part.indices_for(input_axis)
        _require_axis(part.epsilon_axis, f"{source} epsilon sources")
        shape = (len(input_axis), len(part.epsilon_axis))
        coefficients = finite_array(part.coefficients, f"{source} coefficients", shape)
        out.symbolic_parts.append(SymbolicUncertainty(
            _multiply(J, coefficients[order], source), output_axis, part.epsilon_axis, source
        ))
    out.feasible_regions.extend(feasible_regions or [])
    out.model_uncertainty.extend(model_uncertainty or [])
    return out


def combine_independent_covariances(
    parts: list[CovarianceUncertainty], *, axis: Axis,
) -> np.ndarray:
    """Return the sum in the declared order. Caller asserts source independence."""
    _require_axis(axis, "sum")
    if not parts:
        raise ValueError("at least one covariance part is required")
    aligned = [part.covariance_in(axis) for part in parts]
    try:
        total = np.apply_along_axis(math.fsum, 0, np.stack(aligned))
    except OverflowError as error:
        raise ValueError("combined covariance outside numerical range") from error
    return _checked_covariance(total, len(axis), "combined")
