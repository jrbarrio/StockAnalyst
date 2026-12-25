const MARGIN = 8;

/** Puts what floats over the page above its button, or below if it doesn't fit, and always inside the window. */
export function placeBy(button: HTMLElement, floating: HTMLElement) {
  const by = button.getBoundingClientRect(),
    {width, height} = floating.getBoundingClientRect();
  const left = Math.min(Math.max(by.left + by.width / 2 - width / 2, MARGIN), window.innerWidth - width - MARGIN);
  const above = by.top - height - MARGIN;
  const top = above < MARGIN ? Math.min(by.bottom + MARGIN, window.innerHeight - height - MARGIN) : above;
  floating.style.left = `${left}px`;
  floating.style.top = `${Math.max(top, 0)}px`;
}
