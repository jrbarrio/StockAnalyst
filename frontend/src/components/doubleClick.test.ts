import {fireEvent} from '@testing-library/react';
import type {MouseEvent as ReactMouseEvent} from 'react';
import {afterEach, expect, test, vi} from 'vitest';
import {ignoreSecondClick} from './doubleClick';

vi.unmock('./doubleClick');
afterEach(() => document.body.replaceChildren());

/** A button that counts what reaches it, and a press at a place and a time. */
function page() {
  const button = document.body.appendChild(document.createElement('button'));
  const reached: string[] = [];
  for (const type of ['pointerdown', 'mousedown', 'click'])
    button.addEventListener(type, () => void reached.push(type));
  const send = (type: string, x: number, at: number, detail = 1) => {
    const event = new MouseEvent(type, {bubbles: true, cancelable: true, clientX: x, clientY: 100, detail});
    Object.defineProperty(event, 'timeStamp', {value: at});
    return {event, allowed: fireEvent(button, event)};
  };
  const press = (x: number, at: number, until = at + 50) => {
    send('pointerdown', x, at);
    send('mousedown', x, at);
    return send('click', x, until);
  };
  const choose = (x: number, at: number, detail = 1) => {
    const {event} = send('click', x, at, detail);
    ignoreSecondClick({nativeEvent: event} as unknown as ReactMouseEvent);
    reached.length = 0;
  };
  return {reached, press, choose, send};
}
const ALL = ['pointerdown', 'mousedown', 'click'];

test.each([
  ['at the same place', 100, 1150, []],
  ['a little aside', 120, 1150, []],
  ['somewhere else', 130, 1150, ALL],
  ['later', 100, 1550, ALL],
])('a press %s', (_, x, at, expected) => {
  const {reached, press, choose} = page();
  choose(100, 1000);
  press(x, at);
  expect(reached).toEqual(expected);
});

test('a press that starts in time is ignored whole, however long it takes', () => {
  const {reached, press, choose} = page();
  choose(100, 11_000);
  expect(press(100, 11_450, 11_700).allowed).toBe(false);
  expect(reached).toEqual([]);
  press(100, 11_800);
  expect(reached).toEqual(ALL);
});

test('the keyboard is never ignored, nor does it make a press be ignored', () => {
  const {reached, press, choose, send} = page();
  choose(100, 21_000);
  press(100, 21_100);
  send('click', 0, 21_200, 0);
  expect(reached).toEqual(['click']);
  choose(100, 31_000, 0);
  press(100, 31_100);
  expect(reached).toEqual(ALL);
});
