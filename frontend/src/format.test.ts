import {expect, test} from 'vitest';
import cases from './format.cases.json';
import * as format from './format';

const formats: Record<string, (value: number) => string> = {
  number: value => format.number(value),
  whole: value => format.number(value, 0),
  price: value => format.number(value, 4),
  signed: value => format.signed(value),
  percent: value => format.percent(value),
  signedPercent: value => format.signedPercent(value),
  general: value => format.general(value),
};

test.each(cases)('$format of $value, as Python writes it', ({format: name, value, text}) => {
  expect(formats[name]!(Number(value))).toBe(text); // as text, because JSON has no -0
});

test('missing values', () => {
  for (const write of [format.number, format.signed, format.percent, format.signedPercent, format.big]) {
    expect([write(null), write(undefined)]).toEqual(['–', '–']);
  }
  expect(format.money(null, 'EUR')).toBe('–');
});

test('amounts', () => {
  expect(format.money(1541, 'EUR')).toBe('1,541.00 EUR');
  expect(format.money(10, null)).toBe('10.00');
  expect(format.signedMoney(-2.5, 'EUR')).toBe('-2.50 EUR');
  expect([999.994, 1000, 4.56e9, -1.5e6, 2e12].map(format.big)).toEqual([
    '999.99',
    '1.00K',
    '4.56B',
    '-1.50M',
    '2.00T',
  ]);
});

test('dates', () => {
  expect(format.day('2026-01-05')).toBe('05 Jan 2026');
  expect(format.dayAndMonth('2026-12-24')).toBe('24 Dec');
  expect(format.monthAndYear('2027-12-31')).toBe('Dec 2027');
  expect(format.localDate(new Date(2026, 0, 5, 23, 59))).toBe('2026-01-05');
});

test('split ratios', () => {
  expect([3, 0.25, 1 / 3, 1.2, 1.043478].map(format.splitRatio)).toEqual(['3:1', '1:4', '1:3', '1.2', '1.04348']);
});
