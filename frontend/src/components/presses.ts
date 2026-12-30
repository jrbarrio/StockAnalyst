import './doubleClick'; // first, so that the presses it ignores don't count

const CONTROLS = 'a, button, input, label, select, summary, textarea';

let last: Element | null = null;

for (const type of ['pointerdown', 'keydown'] as const)
  window.addEventListener(
    type,
    ({target, defaultPrevented}) => {
      if (!defaultPrevented) last = target instanceof Element ? target : null;
    },
    true,
  );

/** Whether the customer has gone on to read or scroll the page: their last press wasn't on a control. A control that is
 * disabled or goes away loses the focus too, and only then can it be given back without moving them. */
export function hasMovedOn() {
  return last !== null && !last.closest(CONTROLS);
}
