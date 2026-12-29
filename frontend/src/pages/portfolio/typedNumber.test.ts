import {expect, test} from 'vitest';
import {type Language, setLanguage} from '../../language';
import {readTyped} from './typedNumber';

const twoWays = (withDecimals: string, without: string) => ({withDecimals, without});

test.each([
  ['10.35', 10.35, 10.35],
  ['10,35', 10.35, 10.35],
  ['1.234', 1.234, twoWays('1,2340', '1234')],
  ['1,234', twoWays('1.2340', '1234'), 1.234],
  ['1,234.56', 1234.56, 1234.56],
  ['1.234,56', 1234.56, 1234.56],
  ['1.234.567', 1234567, 1234567],
  ['1,234,567', 1234567, 1234567],
  ['0,123', 0.123, 0.123], // thousands never start by 0
  ['1234,567', 1234.567, 1234.567],
  ['-1,234', twoWays('-1.2340', '-1234'), -1.234],
  ['.5', 0.5, 0.5],
  ['12', 12, 12],
  ['-5', -5, -5],
  [' 10 ', 10, 10],
  ['', null, null],
])('%s', (typed, english, spanish) => {
  const read = (expected: unknown) => (typeof expected === 'object' && expected ? expected : {number: expected});
  expect(readTyped(typed)).toEqual(read(english));
  setLanguage('es');
  expect(readTyped(typed)).toEqual(read(spanish));
});

test.each(['8e', '1e5', 'ten', '1 234', '5,', '5.', '1,23,4', '1.23,456', '10 €', '--1', '٣', '-', ',', 'NaN'])(
  'what is not a number: %s',
  typed => {
    expect(readTyped(typed)).toBe('unreadable');
  },
);

test.each<[string, Language, Language, unknown]>([
  ['1.234', 'es', 'en', twoWays('1.2340', '1234')],
  ['1,234', 'es', 'en', twoWays('1.2340', '1234')],
  ['1.234', 'en', 'es', twoWays('1,2340', '1234')],
  ['1,234', 'en', 'es', twoWays('1,2340', '1234')],
  ['10,35', 'es', 'en', {number: 10.35}],
  ['1.234,56', 'es', 'en', {number: 1234.56}],
  ['1234', 'es', 'en', {number: 1234}],
  ['', 'es', 'en', {number: null}],
])('%s, typed in %s and recorded in %s', (typed, typedIn, page, expected) => {
  setLanguage(page);
  expect(readTyped(typed, typedIn)).toEqual(expected);
});
