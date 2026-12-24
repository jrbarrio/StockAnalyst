import {expect, test} from 'vitest';
import {MAP_FALL, MAP_LIMITS, MAP_RISE, MAP_ZERO, returnColor} from './theme';

test.each([
  [0, MAP_ZERO],
  [null, MAP_ZERO],
  [0.02, MAP_RISE],
  [-0.02, MAP_FALL],
  [0.5, MAP_RISE],
  [-0.5, MAP_FALL],
])('a return of %s has its colour', (rate, expected) => {
  expect(returnColor(rate, 0.02)).toBe(expected);
});

test('colours get stronger up to the limit', () => {
  const greens = [0, 0.005, 0.01, 0.015, 0.02].map(rate => channels(returnColor(rate, 0.02))[1]!);
  greens.slice(1).forEach((green, i) => expect(green).toBeGreaterThan(greens[i]!));
});

test.each(Object.values(MAP_LIMITS))('white text can be read on every colour up to %s', limit => {
  for (let step = -10; step <= 10; step++) {
    expect(1.05 / (luminance(returnColor((limit * step) / 10, limit)) + 0.05)).toBeGreaterThanOrEqual(4.5);
  }
});

function channels(color: string) {
  return [1, 3, 5].map(start => parseInt(color.slice(start, start + 2), 16));
}

/** Relative luminance, as WCAG defines it. */
function luminance(color: string) {
  const [red, green, blue] = channels(color)
    .map(value => value / 255)
    .map(value => (value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4));
  return 0.2126 * red! + 0.7152 * green! + 0.0722 * blue!;
}
