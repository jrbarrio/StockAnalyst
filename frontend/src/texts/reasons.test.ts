import {expect, test} from 'vitest';
import {inEnglish, reasonText} from '.';
import cases from './reasons.cases.json';
import type {Reason} from './reasons';

test.each(cases)('$reason in English', ({reason, values, text}) => {
  expect(inEnglish(reasonText(reason as Reason, values))).toBe(text);
});

test('a reason that the page does not know, as it is older than the server', () => {
  expect(inEnglish(reasonText('new_one' as Reason, {}))).toBe('Something went wrong. Reload the page to try again.');
});
