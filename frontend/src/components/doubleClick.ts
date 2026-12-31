/** What closes when it is pressed leaves something else under the pointer, which the second click of a double one would
 * press. */
import type {MouseEvent} from 'react';

const PIXELS = 24;
const MILLISECONDS = 500;

let first = {x: 0, y: 0, at: -Infinity};
let ignoring = false;

/** Whoever presses again at the place of this click has half a second in which nothing happens. */
export function ignoreSecondClick({nativeEvent: {detail, clientX, clientY, timeStamp}}: MouseEvent) {
  if (detail > 0) first = {x: clientX, y: clientY, at: timeStamp}; // it is 0 with the keyboard
}

function isSecond({clientX, clientY, timeStamp}: PointerEvent) {
  return timeStamp - first.at < MILLISECONDS && Math.hypot(clientX - first.x, clientY - first.y) < PIXELS;
}

function ignore(event: UIEvent) {
  if (!ignoring || (event.type === 'click' && event.detail === 0)) return;
  event.preventDefault(); // a menu of the browser opens with the mousedown
  event.stopPropagation();
}

// It is decided once for each press, as its click can come when the time is over.
window.addEventListener('pointerdown', event => (ignoring = isSecond(event)), true);
for (const type of ['pointerdown', 'mousedown', 'click'] as const) window.addEventListener(type, ignore, true);
