"""Deterministic mathematical scalar and vector fields for Fieldloom."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import math

SCALAR_FIELDS = ("metaballs", "ripple", "fbm", "voronoi", "radial")
VECTOR_FIELDS = ("swirl", "curl_noise")
FIELD_TYPES = SCALAR_FIELDS + VECTOR_FIELDS
_MASK64 = (1 << 64) - 1


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{label} must be a finite number")
    return result


def _integer(value: object, label: str, minimum: int | None = None, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer")
    if minimum is not None and value < minimum:
        raise ValueError(f"{label} must be at least {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{label} must be at most {maximum}")
    return value


def _positive(value: object, label: str) -> float:
    result = _number(value, label)
    if result <= 0.0:
        raise ValueError(f"{label} must be greater than zero")
    return result


def _nonnegative(value: object, label: str) -> float:
    result = _number(value, label)
    if result < 0.0:
        raise ValueError(f"{label} must not be negative")
    return result


def _pair(value: object, label: str) -> tuple[float, float]:
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence) or len(value) != 2:
        raise ValueError(f"{label} must be a pair of finite numbers")
    return _number(value[0], label + "[0]"), _number(value[1], label + "[1]")


def _keys(spec: Mapping[str, object], allowed: set[str], label: str) -> None:
    unknown = set(spec) - allowed
    if unknown:
        names = ", ".join(sorted(str(name) for name in unknown))
        raise ValueError(f"field {label} has unknown parameter(s): {names}")


def _validate_metaballs(spec: Mapping[str, object]) -> None:
    _keys(spec, {"type", "balls"}, "metaballs")
    balls = spec.get("balls")
    if isinstance(balls, (str, bytes, bytearray)) or not isinstance(balls, Sequence) or not balls:
        raise ValueError("field metaballs.balls must be a non-empty list")
    if len(balls) > 512:
        raise ValueError("field metaballs.balls must contain at most 512 entries")
    for index, ball in enumerate(balls):
        label = f"field metaballs.balls[{index}]"
        if not isinstance(ball, Mapping):
            raise ValueError(f"{label} must be an object")
        _keys(ball, {"x", "y", "r", "weight"}, label)
        for key in ("x", "y", "r"):
            if key not in ball:
                raise ValueError(f"{label} requires {key}")
        _number(ball["x"], label + ".x")
        _number(ball["y"], label + ".y")
        _positive(ball["r"], label + ".r")
        _positive(ball.get("weight", 1.0), label + ".weight")


def _validate_ripple(spec: Mapping[str, object]) -> None:
    _keys(spec, {"type", "sources"}, "ripple")
    sources = spec.get("sources")
    if isinstance(sources, (str, bytes, bytearray)) or not isinstance(sources, Sequence) or not sources:
        raise ValueError("field ripple.sources must be a non-empty list")
    if len(sources) > 512:
        raise ValueError("field ripple.sources must contain at most 512 entries")
    for index, source in enumerate(sources):
        label = f"field ripple.sources[{index}]"
        if not isinstance(source, Mapping):
            raise ValueError(f"{label} must be an object")
        _keys(source, {"x", "y", "amplitude", "frequency", "decay"}, label)
        if "x" not in source or "y" not in source:
            raise ValueError(f"{label} requires x and y")
        _number(source["x"], label + ".x")
        _number(source["y"], label + ".y")
        _number(source.get("amplitude", 1.0), label + ".amplitude")
        _positive(source.get("frequency", 12.0), label + ".frequency")
        _nonnegative(source.get("decay", 0.05), label + ".decay")


def _noise_parameters(spec: Mapping[str, object], *, curl: bool) -> tuple[int, float, int, float, float, float]:
    label = "curl_noise" if curl else "fbm"
    allowed = {"type", "seed", "scale", "octaves", "gain", "lacunarity"}
    if curl:
        allowed.add("strength")
    _keys(spec, allowed, label)
    seed = _integer(spec.get("seed", 0), f"field {label}.seed")
    scale = _positive(spec.get("scale", 3.0 if curl else 4.0), f"field {label}.scale")
    octaves = _integer(spec.get("octaves", 3 if curl else 4), f"field {label}.octaves", 1, 8)
    gain = _number(spec.get("gain", 0.5), f"field {label}.gain")
    if not 0.0 < gain <= 1.0:
        raise ValueError(f"field {label}.gain must be in (0, 1]")
    lacunarity = _number(spec.get("lacunarity", 2.0), f"field {label}.lacunarity")
    if lacunarity < 1.0:
        raise ValueError(f"field {label}.lacunarity must be at least 1")
    strength = _number(spec.get("strength", 1.0), f"field {label}.strength") if curl else 1.0
    return seed, scale, octaves, gain, lacunarity, strength


def _validate_voronoi(spec: Mapping[str, object]) -> None:
    _keys(spec, {"type", "points", "scale"}, "voronoi")
    points = spec.get("points")
    if isinstance(points, (str, bytes, bytearray)) or not isinstance(points, Sequence) or not points:
        raise ValueError("field voronoi.points must be a non-empty list")
    if len(points) > 512:
        raise ValueError("field voronoi.points must contain at most 512 entries")
    for index, point in enumerate(points):
        _pair(point, f"field voronoi.points[{index}]")
    _positive(spec.get("scale", 1.0), "field voronoi.scale")


def _validate_radial(spec: Mapping[str, object]) -> None:
    _keys(spec, {"type", "center", "frequency", "phase", "decay"}, "radial")
    _pair(spec.get("center", [0.5, 0.5]), "field radial.center")
    _positive(spec.get("frequency", 6.0), "field radial.frequency")
    _number(spec.get("phase", 0.0), "field radial.phase")
    _nonnegative(spec.get("decay", 0.0), "field radial.decay")


def _validate_swirl(spec: Mapping[str, object]) -> None:
    _keys(spec, {"type", "center", "strength", "radius"}, "swirl")
    _pair(spec.get("center", [0.5, 0.5]), "field swirl.center")
    _number(spec.get("strength", 1.0), "field swirl.strength")
    _positive(spec.get("radius", 0.25), "field swirl.radius")


def validate_field(spec: dict) -> None:
    """Validate a field spec and all of its nested parameters."""
    if not isinstance(spec, Mapping):
        raise ValueError("field must be an object")
    kind = spec.get("type")
    if not isinstance(kind, str) or kind not in FIELD_TYPES:
        raise ValueError("field type must be one of: " + ", ".join(FIELD_TYPES))
    if kind == "metaballs":
        _validate_metaballs(spec)
    elif kind == "ripple":
        _validate_ripple(spec)
    elif kind == "fbm":
        _noise_parameters(spec, curl=False)
    elif kind == "voronoi":
        _validate_voronoi(spec)
    elif kind == "radial":
        _validate_radial(spec)
    elif kind == "swirl":
        _validate_swirl(spec)
    else:
        _noise_parameters(spec, curl=True)


def _coordinate(x: float, y: float) -> tuple[float, float]:
    x_value = _number(x, "x")
    y_value = _number(y, "y")
    if not (0.0 <= x_value <= 1.0 and 0.0 <= y_value <= 1.0):
        raise ValueError("field coordinates x and y must be in [0, 1]")
    return x_value, y_value


def _cos_cycles(cycles: float) -> float:
    """Cos(2π*cycles), reducing before multiplication can overflow."""
    if not math.isfinite(cycles):
        raise ValueError("field phase must be finite")
    return math.cos(2.0 * math.pi * math.remainder(cycles, 1.0))


def _mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _smooth(t: float) -> float:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _splitmix64(value: int) -> int:
    value = (value + 0x9E3779B97F4A7C15) & _MASK64
    value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
    value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & _MASK64
    return (value ^ (value >> 31)) & _MASK64


def _lattice(ix: int, iy: int, seed: int) -> float:
    # Mix signed lattice coordinates through explicit modulo-2**64 integer math.
    key = (int(ix) * 0xD6E8FEB86659FD93 + int(iy) * 0xA5A3564E27F8862B + int(seed)) & _MASK64
    mantissa = _splitmix64(key) >> 11
    return mantissa / float(1 << 53)


def _value_noise(x: float, y: float, seed: int) -> float:
    sx = x * 1.0
    sy = y * 1.0
    if not (math.isfinite(sx) and math.isfinite(sy)):
        raise ValueError("field frequency produced non-finite noise coordinates")
    ix, iy = math.floor(sx), math.floor(sy)
    fx, fy = sx - ix, sy - iy
    ux, uy = _smooth(fx), _smooth(fy)
    a = _lattice(ix, iy, seed)
    b = _lattice(ix + 1, iy, seed)
    c = _lattice(ix, iy + 1, seed)
    d = _lattice(ix + 1, iy + 1, seed)
    top = _mix(a, b, ux)
    bottom = _mix(c, d, ux)
    return _mix(top, bottom, uy)


def _fbm(x: float, y: float, seed: int, scale: float, octaves: int, gain: float, lacunarity: float) -> float:
    total = 0.0
    amplitude = 1.0
    frequency = scale
    amplitude_sum = 0.0
    for octave in range(octaves):
        nx, ny = x * frequency, y * frequency
        if not (math.isfinite(nx) and math.isfinite(ny)):
            raise ValueError("field frequency produced non-finite noise coordinates")
        total += amplitude * _value_noise(nx, ny, seed + octave * 0x9E3779B97F4A7C15)
        amplitude_sum += amplitude
        amplitude *= gain
        frequency *= lacunarity
    if amplitude_sum == 0.0:
        return 0.5
    result = total / amplitude_sum
    if not math.isfinite(result):
        raise ValueError("field evaluation produced a non-finite value")
    return min(1.0, max(0.0, result))


def _scalar_value(spec: Mapping[str, object], kind: str, x: float, y: float) -> float:
    if kind == "metaballs":
        total = 0.0
        for ball in spec["balls"]:
            dx = x - float(ball["x"])
            dy = y - float(ball["y"])
            radius = float(ball["r"])
            term = float(ball.get("weight", 1.0)) * (radius * radius) / (dx * dx + dy * dy + 1e-6)
            total += term
    elif kind == "ripple":
        total = 0.0
        for source in spec["sources"]:
            distance = math.hypot(x - float(source["x"]), y - float(source["y"]))
            frequency = float(source.get("frequency", 12.0))
            phase = _cos_cycles(frequency * distance)
            decay = math.exp(-float(source.get("decay", 0.05)) * distance)
            total += float(source.get("amplitude", 1.0)) * phase * decay
    elif kind == "fbm":
        seed, scale, octaves, gain, lacunarity, _strength = _noise_parameters(spec, curl=False)
        total = _fbm(x, y, seed, scale, octaves, gain, lacunarity)
    elif kind == "voronoi":
        scale = float(spec.get("scale", 1.0))
        distances = sorted(math.hypot((x - float(point[0])) * scale, (y - float(point[1])) * scale)
                           for point in spec["points"])
        total = distances[0] if len(distances) == 1 else distances[1] - distances[0]
    else:
        cx, cy = _pair(spec.get("center", [0.5, 0.5]), "field radial.center")
        distance = math.hypot(x - cx, y - cy)
        frequency = float(spec.get("frequency", 6.0))
        cycles = frequency * distance + float(spec.get("phase", 0.0)) / (2.0 * math.pi)
        total = _cos_cycles(cycles) * math.exp(-float(spec.get("decay", 0.0)) * distance)
    if not math.isfinite(total):
        raise ValueError("field evaluation produced a non-finite value")
    return float(total)


def evaluate_field(spec: dict, x: float, y: float) -> float:
    """Evaluate one scalar field at normalized coordinates x,y in [0,1]."""
    validate_field(spec)
    kind = spec["type"]
    if kind not in SCALAR_FIELDS:
        raise ValueError(f"field {kind} is a vector field and cannot be evaluated as a scalar")
    x, y = _coordinate(x, y)
    return _scalar_value(spec, kind, x, y)


def _vector_value(spec: Mapping[str, object], kind: str, x: float, y: float) -> tuple[float, float]:
    if kind == "swirl":
        cx, cy = _pair(spec.get("center", [0.5, 0.5]), "field swirl.center")
        strength = float(spec.get("strength", 1.0))
        radius = float(spec.get("radius", 0.25))
        dx, dy = x - cx, y - cy
        distance = math.hypot(dx, dy)
        factor = strength * math.exp(-((distance / radius) ** 2)) / radius
        vector = (-dy * factor, dx * factor)
    else:
        seed, scale, octaves, gain, lacunarity, strength = _noise_parameters(spec, curl=True)
        epsilon = 1e-4
        dx = (_fbm(x + epsilon, y, seed, scale, octaves, gain, lacunarity)
              - _fbm(x - epsilon, y, seed, scale, octaves, gain, lacunarity)) / (2.0 * epsilon)
        dy = (_fbm(x, y + epsilon, seed, scale, octaves, gain, lacunarity)
              - _fbm(x, y - epsilon, seed, scale, octaves, gain, lacunarity)) / (2.0 * epsilon)
        vector = (strength * dy, -strength * dx)
    if not all(math.isfinite(component) for component in vector):
        raise ValueError("vector field produced a non-finite value")
    return float(vector[0]), float(vector[1])


def flow_vector(spec: dict, x: float, y: float) -> tuple[float, float]:
    """Evaluate a vector field at normalized coordinates x,y in [0,1]."""
    validate_field(spec)
    kind = spec["type"]
    if kind not in VECTOR_FIELDS:
        raise ValueError(f"field {kind} is a scalar field and cannot be evaluated as a vector")
    x, y = _coordinate(x, y)
    return _vector_value(spec, kind, x, y)


def trace_streamline(spec: dict, x0: float, y0: float, *, steps: int = 60, step_size: float = 0.006,
                     bounds: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)) -> list[tuple[float, float]]:
    """Trace a deterministic second-order midpoint (RK2) streamline."""
    validate_field(spec)
    if spec["type"] not in VECTOR_FIELDS:
        raise ValueError("trace_streamline requires a vector field")
    start_x, start_y = _number(x0, "x0"), _number(y0, "y0")
    _integer(steps, "steps", 1, 10000)
    step_size = _positive(step_size, "step_size")
    if isinstance(bounds, (str, bytes, bytearray)) or not isinstance(bounds, Sequence) or len(bounds) != 4:
        raise ValueError("bounds must contain four finite numbers")
    xmin, ymin, xmax, ymax = (_number(value, "bounds") for value in bounds)
    if xmin >= xmax or ymin >= ymax:
        raise ValueError("bounds must have minimum less than maximum on both axes")

    def inside(px: float, py: float) -> bool:
        return math.isfinite(px) and math.isfinite(py) and xmin <= px <= xmax and ymin <= py <= ymax

    if not inside(start_x, start_y):
        return []
    points = [(start_x, start_y)]
    x, y = start_x, start_y
    for _ in range(steps):
        vx, vy = _vector_value(spec, spec["type"], x, y)
        # Reject a whole step when its initial tangent already exits the
        # bounds; this avoids a curved RK2 midpoint re-entering from outside.
        if not inside(x + step_size * vx, y + step_size * vy):
            break
        mid_x, mid_y = x + 0.5 * step_size * vx, y + 0.5 * step_size * vy
        if not inside(mid_x, mid_y):
            break
        mid_vx, mid_vy = _vector_value(spec, spec["type"], mid_x, mid_y)
        next_x, next_y = x + step_size * mid_vx, y + step_size * mid_vy
        if not inside(next_x, next_y):
            break
        points.append((next_x, next_y))
        x, y = next_x, next_y
    return points


__all__ = ["SCALAR_FIELDS", "VECTOR_FIELDS", "FIELD_TYPES", "validate_field", "evaluate_field", "flow_vector", "trace_streamline"]
