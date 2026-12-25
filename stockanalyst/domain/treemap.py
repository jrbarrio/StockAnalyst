"""The layout of the map of the holdings, for the PDF. The page has the same one in frontend/src/charts/treemap.ts."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Place:
    x: float
    y: float
    width: float
    height: float


def treemap(sizes, width, height) -> list[Place]:
    """Squarified: rectangles as square as possible, with areas in proportion to `sizes` (largest first)."""
    total = sum(sizes)
    rest = [size / total * width * height for size in sizes]
    places = []
    x, y = 0.0, 0.0
    while rest:
        side = min(width, height)
        count = 1
        while count < len(rest) and worst_ratio(rest[: count + 1], side) <= worst_ratio(rest[:count], side):
            count += 1
        thickness = sum(rest[:count]) / side
        offset = 0.0
        for area in rest[:count]:
            length = area / thickness
            if width >= height:
                places.append(Place(x, y + offset, thickness, length))
            else:
                places.append(Place(x + offset, y, length, thickness))
            offset += length
        if width >= height:
            x, width = x + thickness, width - thickness
        else:
            y, height = y + thickness, height - thickness
        rest = rest[count:]
    return places


def worst_ratio(areas, side):
    """How far from square is the worst rectangle of a row along a side of the free space."""
    row = sum(areas)
    return max(max(side**2 * area / row**2, row**2 / (side**2 * area)) for area in areas)
