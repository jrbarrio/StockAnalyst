import {expect, test} from 'vitest';
import {treemap} from './treemap';
import cases from './treemap.cases.json';

test('areas are in proportion to the sizes and fill the map', () => {
  const sizes = [500, 300, 120, 50, 20, 9, 1];
  const places = treemap(
    sizes.map(size => ({size})),
    800,
    400,
  );
  places.forEach(({tile, width, height}) => expect(width * height).toBeCloseTo((tile.size / 1000) * 320_000));
  for (const {x, y, width, height} of places) {
    expect(Math.min(x, y)).toBeGreaterThanOrEqual(0);
    expect(x + width).toBeLessThanOrEqual(800.001);
    expect(y + height).toBeLessThanOrEqual(400.001);
  }
});

test('a single tile takes the whole map', () => {
  expect(treemap([{size: 3}], 800, 400)).toEqual([{tile: {size: 3}, x: 0, y: 0, width: 800, height: 400}]);
});

test('the layout is that of the PDF, which Python calculates', () => {
  for (const {width, height, sizes, places} of cases) {
    const found = treemap(
      sizes.map(size => ({size})),
      width,
      height,
    );
    expect(found).toHaveLength(places.length);
    found.forEach((place, index) => {
      const [x, y, w, h] = places[index]!;
      expect(place.x).toBeCloseTo(x!, 3);
      expect(place.y).toBeCloseTo(y!, 3);
      expect(place.width).toBeCloseTo(w!, 3);
      expect(place.height).toBeCloseTo(h!, 3);
    });
  }
});
