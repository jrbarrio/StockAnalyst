const MARGIN = 8;

/** Puts what floats over the page beside its button. */
export type Placing = (button: HTMLElement, floating: HTMLElement) => void;

/** Above, or below if it doesn't fit. */
export const placeBy: Placing = (button, floating) => {
  const by = button.getBoundingClientRect(),
    {width, height} = floating.getBoundingClientRect();
  const above = by.top - height - MARGIN;
  placeInWindow(floating, by.left + by.width / 2 - width / 2, above < MARGIN ? by.bottom + MARGIN : above);
};

/** Below, with their right edges aligned. */
export const placeBelow: Placing = (button, floating) => {
  const by = button.getBoundingClientRect();
  placeInWindow(floating, by.right - floating.getBoundingClientRect().width, by.bottom + MARGIN);
};

/** As near as it can be without leaving the window. */
function placeInWindow(floating: HTMLElement, left: number, top: number) {
  const {width, height} = floating.getBoundingClientRect();
  floating.style.left = `${Math.min(Math.max(left, MARGIN), window.innerWidth - width - MARGIN)}px`;
  floating.style.top = `${Math.max(Math.min(top, window.innerHeight - height - MARGIN), 0)}px`;
}
