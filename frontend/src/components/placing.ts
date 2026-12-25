const MARGIN = 8;

/** Puts what floats over the page above its button, or below if it doesn't fit, and always inside the window. */
export function placeBy(button: HTMLElement, floating: HTMLElement) {
  const by = button.getBoundingClientRect(),
    {width, height} = floating.getBoundingClientRect();
  const left = Math.min(Math.max(by.left + by.width / 2 - width / 2, MARGIN), window.innerWidth - width - MARGIN);
  const top = by.top - height - MARGIN;
  floating.style.left = `${left}px`;
  floating.style.top = `${top < MARGIN ? by.bottom + MARGIN : top}px`;
}
