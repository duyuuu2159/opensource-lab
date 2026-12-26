"""Weighted median cuts, centroid refinement and masked error diffusion."""

from collections import Counter
from collections.abc import Sequence
from typing import TypeAlias

RGB: TypeAlias = tuple[int, int, int]
Bucket: TypeAlias = list[tuple[RGB, int]]
WEIGHTS = (2, 4, 3)


def _mean(samples: Bucket) -> RGB:
    total = sum(n for _, n in samples)
    return tuple((sum(c[k] * n for c, n in samples) + total // 2) // total for k in range(3))


def _split_score(samples: Bucket) -> tuple[int, int]:
    # Choose the axis with the largest weighted sum of squared errors.
    center = _mean(samples)
    return max(
        (weight * sum(n * (c[k] - center[k]) ** 2 for c, n in samples), k)
        for k, weight in enumerate(WEIGHTS)
    )


def _nearest(color: RGB, palette: Sequence[RGB]) -> int:
    r, g, b = color
    best, distance = 0, 10**9
    for i, (rr, gg, bb) in enumerate(palette):
        score = 2 * (r - rr) ** 2 + 4 * (g - gg) ** 2 + 3 * (b - bb) ** 2
        if score < distance:
            best, distance = i, score
    return best


def reduce_palette(samples: list[RGB | None], limit: int) -> list[RGB]:
    freq = Counter(c for c in samples if c is not None)
    if len(freq) <= limit:
        return sorted(freq)
    # Limit clustering work on photos while keeping the exact original weights.
    if len(freq) > 4096:
        bins: dict[RGB, Bucket] = {}
        for (r, g, b), n in freq.items():
            bins.setdefault((r >> 4, g >> 4, b >> 4), []).append(((r, g, b), n))
        colors = [(_mean(group), sum(n for _, n in group)) for group in bins.values()]
    else:
        colors = list(freq.items())

    groups = [(_split_score(colors), colors)]
    while len(groups) < limit:
        index = max(range(len(groups)), key=lambda j: groups[j][0])
        (score, axis), group = groups.pop(index)
        if not score:
            groups.append(((score, axis), group))
            break
        group.sort(key=lambda pair: (pair[0][axis], pair[0]))
        target = sum(n for _, n in group)
        running = 0
        for cut in range(1, len(group)):
            running += group[cut - 1][1]
            if running * 2 >= target:
                break
        for half in (group[:cut], group[cut:]):
            groups.append((_split_score(half), half))

    palette = [_mean(group) for _, group in groups]
    for _ in range(5):
        assignments: list[Bucket] = [[] for _ in palette]
        for c, n in colors:
            assignments[_nearest(c, palette)].append((c, n))
        updated = [_mean(bucket) for bucket in assignments if bucket]
        if updated == palette:
            break
        palette = updated
    return sorted(set(palette))


def map_colors(
    samples: list[RGB | None], width: int, palette: Sequence[RGB], dither: bool
) -> list[int | None]:
    if not dither:
        lookup = {c: _nearest(c, palette) for c in set(samples) if c is not None}
        return [lookup[c] if c is not None else None for c in samples]

    # Serpentine Floyd–Steinberg. Errors aimed at holes or off-grid are dropped.
    indices: list[int | None] = [None] * len(samples)
    pending = [[0.0] * 3 for _ in range(width)]
    for y in range(len(samples) // width):
        step = -1 if y % 2 else 1
        current = pending
        pending = [[0.0] * 3 for _ in range(width)]
        for x in range(width)[::step]:
            i = y * width + x
            original = samples[i]
            if original is None:
                continue
            color = tuple(max(0, min(255, round(v + e))) for v, e in zip(original, current[x]))
            j = _nearest(color, palette)
            indices[i] = j
            for row, target, weight in (
                (current, x + step, 7),
                (pending, x - step, 3),
                (pending, x, 5),
                (pending, x + step, 1),
            ):
                if 0 <= target < width:
                    for k in range(3):
                        row[target][k] += (color[k] - palette[j][k]) * weight / 16
    return indices
