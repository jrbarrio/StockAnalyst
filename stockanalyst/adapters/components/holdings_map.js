const GAP = 4;

/** Squarified treemap: rectangles as square as possible, with areas in proportion to the sizes (largest first). */
function treemap(tiles, width, height) {
  const total = tiles.reduce((sum, tile) => sum + tile.size, 0);
  const placed = [];
  let x = 0, y = 0, w = width, h = height;
  let rest = tiles.map(tile => ({tile, area: tile.size / total * width * height}));
  while (rest.length) {
    const side = Math.min(w, h);
    const areaOf = row => row.reduce((sum, item) => sum + item.area, 0);
    const worstRatio = row => {
      const area = areaOf(row);
      return Math.max(...row.map(item => Math.max(side ** 2 * item.area / area ** 2, area ** 2 / (side ** 2 * item.area))));
    };
    let count = 1;
    while (count < rest.length && worstRatio(rest.slice(0, count + 1)) <= worstRatio(rest.slice(0, count))) count++;
    const row = rest.slice(0, count), thickness = areaOf(row) / side;
    let offset = 0;
    for (const {tile, area} of row) {
      const length = area / thickness;
      placed.push(w >= h ? {tile, x, y: y + offset, w: thickness, h: length} : {tile, x: x + offset, y, w: length, h: thickness});
      offset += length;
    }
    if (w >= h) { x += thickness; w -= thickness; } else { y += thickness; h -= thickness; }
    rest = rest.slice(count);
  }
  return placed;
}

function line(className, text) {
  const span = document.createElement('span');
  span.className = className;
  span.textContent = text;  // never as HTML: names come from Yahoo
  return span;
}

function tileButton({tile, x, y, w, h}, open) {
  const button = document.createElement('button');
  button.type = 'button';
  button.dataset.symbol = tile.symbol;
  button.className = w < 110 || h < 70 ? 'tiny' : w < 230 || h < 150 ? 'small' : '';
  button.setAttribute('aria-label', `Open ${tile.symbol}: ${tile.name}, ${tile.change}, ${tile.value}`);
  button.title = `${tile.symbol}: ${tile.name}, ${tile.change}, ${tile.value}`;
  Object.assign(button.style, {left: `${x}px`, top: `${y}px`, width: `${Math.max(w - GAP, 1)}px`,
    height: `${Math.max(h - GAP, 1)}px`, background: tile.color});
  button.append(line('symbol', tile.symbol), line('name', tile.name), line('change', tile.change), line('value', tile.value));
  button.onclick = () => open(tile.symbol);
  return button;
}

/** Leave only the lines that fit whole, the most important first; without its symbol, a tile's figures mean nothing. */
function fitLines(button) {
  const lines = ['symbol', 'change', 'name', 'value'].map(name => button.querySelector(`.${name}`));
  lines.forEach(element => { element.hidden = true; });
  for (const element of lines) {
    element.hidden = false;
    if (button.scrollHeight > button.clientHeight || button.scrollWidth > button.clientWidth) element.hidden = true;
    if (lines[0].hidden) return;
  }
}

function draw(map, tiles, open) {
  const focused = map.getRootNode().activeElement?.dataset.symbol;
  const buttons = treemap(tiles, map.clientWidth + GAP, map.clientHeight + GAP).map(place => tileButton(place, open));
  map.replaceChildren(...buttons);
  buttons.forEach(fitLines);
  buttons.find(button => button.dataset.symbol === focused)?.focus();
}

export default function ({data, parentElement, setTriggerValue}) {
  let map = parentElement.querySelector('.holdings-map');
  if (!map) {
    map = document.createElement('div');
    map.className = 'holdings-map';
    parentElement.appendChild(map);
  }
  const redraw = () => draw(map, data.tiles, symbol => setTriggerValue('opened', symbol));
  redraw();
  document.fonts.ready.then(redraw);  // what fits depends on the font
  let width = map.clientWidth;
  const observer = new ResizeObserver(() => {
    if (map.clientWidth !== width) { width = map.clientWidth; redraw(); }
  });
  observer.observe(map);
  map.stopWatching?.();
  map.stopWatching = () => observer.disconnect();
  return map.stopWatching;
}
