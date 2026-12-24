export interface Place<T> {
  tile: T;
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Squarified treemap: rectangles as square as possible, with areas in proportion to the sizes (largest first). */
export function treemap<T extends {size: number}>(tiles: T[], width: number, height: number): Place<T>[] {
  const total = tiles.reduce((sum, tile) => sum + tile.size, 0);
  const placed: Place<T>[] = [];
  let x = 0,
    y = 0,
    w = width,
    h = height;
  let rest = tiles.map(tile => ({tile, area: (tile.size / total) * width * height}));
  while (rest.length) {
    const side = Math.min(w, h);
    const areas = rest.map(({area}) => area);
    let count = 1;
    while (
      count < rest.length &&
      worstRatio(areas.slice(0, count + 1), side) <= worstRatio(areas.slice(0, count), side)
    )
      count++;
    const row = rest.slice(0, count),
      thickness = sum(areas.slice(0, count)) / side;
    let offset = 0;
    for (const {tile, area} of row) {
      const length = area / thickness;
      placed.push(
        w >= h
          ? {tile, x, y: y + offset, width: thickness, height: length}
          : {tile, x: x + offset, y, width: length, height: thickness},
      );
      offset += length;
    }
    if (w >= h) {
      x += thickness;
      w -= thickness;
    } else {
      y += thickness;
      h -= thickness;
    }
    rest = rest.slice(count);
  }
  return placed;
}

/** How far from square is the worst rectangle of a row along a side of the free space. */
function worstRatio(areas: number[], side: number) {
  const row = sum(areas);
  return Math.max(...areas.map(area => Math.max((side ** 2 * area) / row ** 2, row ** 2 / (side ** 2 * area))));
}

function sum(values: number[]) {
  return values.reduce((total, value) => total + value, 0);
}
