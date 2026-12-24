function element(tag, className, text = '') {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;  // never as HTML: names come from Yahoo
  return node;
}

function tickerButton(mark, selected, choose) {
  const button = element('button', mark.entry_signal ? 'ticker entry' : 'ticker', mark.symbol);
  button.type = 'button';
  button.title = mark.name;
  button.dataset.symbol = mark.symbol;
  button.setAttribute('aria-pressed', mark.symbol === selected);
  button.setAttribute('aria-label', `${mark.symbol}: ${mark.name}, ${mark.timing} timing signals and `
    + `${mark.fundamentals} fundamentals met${mark.entry_signal ? ', entry signal' : ''}`);
  button.onclick = () => choose(mark.symbol);
  return button;
}

function cell(timing, fundamentals, data, choose) {
  const signal = timing >= data.minTiming;
  const node = element('div', signal && fundamentals === data.criteria ? 'cell all' : signal ? 'cell signal' : 'cell');
  node.dataset.timing = timing;
  node.dataset.fundamentals = fundamentals;
  node.append(...data.marks.filter(mark => mark.timing === timing && mark.fundamentals === fundamentals)
    .map(mark => tickerButton(mark, data.selected, choose)));
  return node;
}

function legend() {
  const node = element('p', 'legend');
  for (const [className, text] of [['all', 'All criteria met'], ['entry', 'Entry signal']]) {
    const item = element('span', '');
    item.append(element('i', className), text);
    node.append(item);
  }
  return node;
}

export default function ({data, parentElement, setTriggerValue}) {
  let grid = parentElement.querySelector('.alerts-grid');
  const focused = grid?.getRootNode().activeElement?.dataset.symbol;
  if (!grid) {
    grid = element('div', 'alerts-grid');
    parentElement.appendChild(grid);
  }
  const levels = Array.from({length: data.criteria + 1}, (_, level) => level);
  const choose = symbol => setTriggerValue('chosen', symbol);
  const cells = element('div', 'cells');
  cells.style.gridTemplateColumns = `auto repeat(${levels.length}, minmax(0, 1fr))`;
  cells.style.gridTemplateRows = `repeat(${levels.length}, minmax(84px, auto)) auto`;
  for (const fundamentals of [...levels].reverse()) {
    cells.append(element('span', 'level', fundamentals), ...levels.map(timing => cell(timing, fundamentals, data, choose)));
  }
  cells.append(element('span', ''), ...levels.map(timing => element('span', 'level', timing)));
  grid.replaceChildren(element('p', 'axis', 'Fundamentals met'), cells, element('p', 'axis across', 'Timing signals met'),
    legend());
  if (focused) [...grid.querySelectorAll('button')].find(button => button.dataset.symbol === focused)?.focus();
}
