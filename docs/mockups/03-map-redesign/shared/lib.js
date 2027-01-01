// Formatting, charts and bindings shared by the mockups. Each page brings its own markup and CSS;
// colours come from the CSS custom properties of the element a chart is drawn in.
const PERIODS = ['1M', '3M', '6M', 'YTD', '1Y', '2Y', '5Y', '10Y', 'Max'];
const WEEKLY = ['10Y', 'Max'];
const TODAY = '2026-12-24';
const VIEWS = ['Total value', 'By stock', 'Gain'];
const F = DATA.figures;
const SHORT_CRITERIA = ['Yield over 5-year average', 'Payout under 80%', '5 years, no cuts', 'P/E under 20',
  'RSI recovering', 'Near lower Bollinger', 'Near rising SMA 200', 'EMA 12 above 26'];

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

// ---- Formatting ----
const num = (v, digits = 2) => v == null ? '–'
  : v.toLocaleString('en-GB', {minimumFractionDigits: digits, maximumFractionDigits: digits}).replace('-', '−');
const signed = (v, digits = 2) => v == null ? '–' : (v >= 0 ? '+' : '') + num(v, digits);
const pct = (v, digits = 2) => v == null ? '–' : num(v * 100, digits) + '%';
const spct = (v, digits = 2) => v == null ? '–' : signed(v * 100, digits) + '%';
const count = v => v.toLocaleString('en-GB', {maximumFractionDigits: 4});
const big = v => v == null ? '–' : v >= 1e9 ? num(v / 1e9) + 'B' : v >= 1e6 ? num(v / 1e6) + 'M' : num(v / 1e3) + 'K';
const day = (iso, options = {day: 'numeric', month: 'short', year: 'numeric'}) =>
  new Date(iso + 'T00:00Z').toLocaleDateString('en-GB', {...options, timeZone: 'UTC'}).replace('Sept', 'Sep');
const tone = v => v == null ? '' : v >= 0 ? 'up' : 'down';
const delta = (v, digits = 2) => `<span class="${tone(v)}">${spct(v, digits)}</span>`;
const capital = s => s[0].toUpperCase() + s.slice(1);
const help = text => `<button type="button" class="help" aria-label="${text}" title="${text}">?</button>`;

// ---- Controls ----
function segmented(element, options, selected, onChange) {
  element.setAttribute('role', 'group');
  element.innerHTML = options.map(o => `<button type="button" aria-pressed="${o === selected}">${o}</button>`).join('');
  element.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button) return;
    $$('button', element).forEach(b => b.setAttribute('aria-pressed', b === button));
    onChange(button.textContent);
  });
}

function tabs(element, names, onSelect) {
  element.setAttribute('role', 'tablist');
  element.innerHTML = names.map((n, i) => `<button type="button" role="tab" aria-selected="${!i}">${n}</button>`).join('');
  element.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button) return;
    $$('button', element).forEach(b => b.setAttribute('aria-selected', b === button));
    onSelect(button.textContent);
  });
}

// ---- Drawing helpers ----
const css = (element, name) => getComputedStyle(element).getPropertyValue(name).trim();
const stockColor = (element, symbol) => css(element, `--s${DATA.holdings.findIndex(h => h.symbol === symbol) + 1}`) || css(element, '--muted');

function niceTicks(low, high, wanted = 5) {
  const raw = (high - low || 1) / wanted, power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map(m => m * power).find(s => s >= raw);
  const ticks = [];
  for (let t = Math.ceil(low / step) * step; t <= high + step * 1e-6; t += step) ticks.push(+t.toFixed(6));
  return ticks;
}

function dateTicks(dates, wanted = 7) {
  const months = [];
  dates.forEach((d, i) => { if (i && d.slice(0, 7) !== dates[i - 1].slice(0, 7)) months.push(i); });
  if (months.length < 3) {
    const step = Math.max(1, Math.ceil(dates.length / 6));
    return dates.map((d, i) => i).filter(i => i % step === 0 && i < dates.length - step / 2)
      .map(i => [i, day(dates[i], {day: 'numeric', month: 'short'})]);
  }
  const years = months.filter(i => dates[i].slice(5, 7) === '01');
  if (years.length > 3) return years.map(i => [i, dates[i].slice(0, 4)]);
  const step = Math.ceil(months.length / wanted);
  return months.filter((_, k) => k % step === 0).map(i => [i, day(dates[i], {month: 'short', year: 'numeric'})]);
}

/** Crosshair and tooltip for a chart over `dates`; `rows(i)` gives [colour, value, label] lines. */
function crosshair(element, dates, x, top, bottom, rows, title = i => day(dates[i])) {
  const svg = $('svg', element), tip = document.createElement('div');
  tip.className = 'tip';
  tip.hidden = true;
  element.append(tip);
  const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
  line.setAttribute('class', 'cross');
  line.setAttribute('y1', top);
  line.setAttribute('y2', bottom);
  line.style.display = 'none';
  svg.append(line);
  let current = dates.length - 1;
  const hide = () => { tip.hidden = true; line.style.display = 'none'; };
  const show = i => {
    current = Math.max(0, Math.min(dates.length - 1, i));
    const px = x(current);
    line.style.display = '';
    line.setAttribute('x1', px);
    line.setAttribute('x2', px);
    tip.replaceChildren(Object.assign(document.createElement('time'), {textContent: title(current)}));
    for (const [color, value, label] of rows(current)) {
      const row = document.createElement('div'), key = document.createElement('i');
      key.style.background = color;
      row.append(key, Object.assign(document.createElement('b'), {textContent: value}),
        Object.assign(document.createElement('span'), {textContent: label}));
      tip.append(row);
    }
    tip.hidden = false;
    const width = tip.offsetWidth;
    tip.style.left = (px + 14 + width > element.clientWidth ? px - 14 - width : px + 14) + 'px';
    tip.style.top = top + 'px';
  };
  const span = x(dates.length - 1) - x(0) || 1;
  svg.onpointermove = e => show(Math.round((e.clientX - svg.getBoundingClientRect().left - x(0)) / span * (dates.length - 1)));
  svg.onpointerleave = hide;
  svg.tabIndex = 0;
  svg.onfocus = () => { if (svg.matches(':focus-visible')) show(current); };
  svg.onblur = hide;
  svg.onkeydown = e => {
    const move = {ArrowLeft: -1, ArrowRight: 1, PageUp: -20, PageDown: 20}[e.key];
    if (move) { e.preventDefault(); show(current + move); }
  };
}

const pathOf = (values, x, y, step) => values.map((v, i) => v == null ? '' :
  (i && values[i - 1] != null ? (step ? `H${x(i).toFixed(1)}V` : `L${x(i).toFixed(1)} `) : `M${x(i).toFixed(1)} `) + y(v).toFixed(1)).join('');

const frame = (width, height, label, body) =>
  `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${label}">${body}</svg>`;

// ---- Portfolio ----
/** The stored days of the period; for 10Y and Max one a week, counting back from the valuation date (VAL-04). */
function portfolioDays(period) {
  const {dates} = DATA.history, start = DATA.periods[period].start, end = Date.parse(F.asOf);
  return dates.map((d, i) => i).filter(i => dates[i] >= start
    && (!WEEKLY.includes(period) || (end - Date.parse(dates[i])) / 864e5 % 7 === 0));
}

function portfolioChart(element, {period, view, height = 360, labels = true}) {
  const H = DATA.history, days = portfolioDays(period), dates = days.map(i => H.dates[i]);
  const symbols = DATA.holdings.map(h => h.symbol), sold = Object.keys(H.values).filter(s => !symbols.includes(s));
  const all = [...symbols, ...sold], pick = values => days.map(i => values[i]);
  const total = days.map(i => all.reduce((sum, s) => sum + H.values[s][i], 0));
  const invested = pick(H.invested), dividends = pick(H.dividends);
  const withDividends = total.map((v, i) => v + dividends[i]), gain = withDividends.map((v, i) => v - invested[i]);
  const color = name => css(element, name);
  const width = element.clientWidth, left = 48, right = labels ? 122 : 14, top = 12, bottom = height - 26;
  const isGain = view === 'Gain';
  const high = isGain ? Math.max(0, ...gain) : Math.max(...withDividends, ...invested), low = isGain ? Math.min(0, ...gain) : 0;
  const ticks = niceTicks(low, high * 1.04), max = Math.max(high * 1.04, ticks.at(-1));
  const x = i => left + (width - left - right) * (dates.length > 1 ? i / (dates.length - 1) : .5);
  const y = v => bottom - (bottom - top) * (v - low) / (max - low);
  const euros = v => !v ? '0' : Math.abs(v) >= 1000 || max >= 10000 ? num(v / 1000, ticks[1] % 1000 ? 1 : 0) + 'K' : num(v, 0);
  let body = ticks.map(t => `<line class="${t ? 'grid' : 'axis'}" x1="${left}" x2="${width - right}" y1="${y(t)}" y2="${y(t)}"/>`
    + `<text class="tick" x="${left - 8}" y="${y(t) + 4}" text-anchor="end">${euros(t)}</text>`).join('')
    + dateTicks(dates).map(([i, label]) => `<text class="tick" x="${x(i)}" y="${height - 6}" text-anchor="middle">${label}</text>`).join('');
  const stroke = (values, c, {dash = '', step = false, w = 2} = {}) =>
    `<path d="${pathOf(values, x, y, step)}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linejoin="round" stroke-dasharray="${dash}"/>`;
  const area = (values, base = y(0)) => `${pathOf(values, x, y)}L${x(values.length - 1)} ${base}L${x(0)} ${base}Z`;
  const reference = [
    ['Value + dividends', withDividends, color('--with-dividends'), {}],
    ['Net invested', invested, color('--invested'), {dash: '6 4', step: true, w: 1.5}],
    ['Dividends collected', dividends, color('--dividends'), {step: true, w: 1.5}]];
  let rows, legend;
  if (isGain) {
    body += `<defs><clipPath id="above"><rect x="0" y="0" width="${width}" height="${y(0)}"/></clipPath>`
      + `<clipPath id="below"><rect x="0" y="${y(0)}" width="${width}" height="${height}"/></clipPath></defs>`
      + ['up', 'down'].map((t, k) => `<g clip-path="url(#${k ? 'below' : 'above'})"><path d="${area(gain)}" fill="${color(`--${t}-mark`)}" opacity=".18"/>`
        + stroke(gain, color(`--${t}-mark`)) + '</g>').join('');
    rows = i => [[color(gain[i] >= 0 ? '--up-mark' : '--down-mark'), signed(gain[i], 0) + ' EUR', 'Gain']];
    legend = [];
  } else if (view === 'By stock') {
    const base = dates.map(() => 0);
    for (const symbol of [...all].reverse()) {  // the largest holding on top
      const lower = [...base];
      pick(H.values[symbol]).forEach((v, i) => { base[i] += v; });
      const back = lower.map((v, i) => `L${x(i).toFixed(1)} ${y(v).toFixed(1)}`).reverse().join('');
      body += `<path d="${pathOf(base, x, y)}${back}Z" fill="${stockColor(element, symbol)}" stroke="${color('--chart-surface')}" stroke-width="1"/>`;
    }
    body += reference.map(([, v, c, o]) => stroke(v, c, o)).join('');
    const shown = all.filter(s => pick(H.values[s]).some(v => v));
    rows = i => [...shown.map(s => [stockColor(element, s), num(H.values[s][days[i]], 0) + ' EUR', s]),
      ...reference.map(([n, v, c]) => [c, num(v[i], 0) + ' EUR', n])];
    legend = [...shown.map(s => [stockColor(element, s), s, 'box']), ...reference.map(([n, , c]) => [c, n, 'line'])];
  } else {
    body += `<path d="${area(total)}" fill="${color('--value')}" opacity="var(--wash, .12)"/>`
      + reference.map(([, v, c, o]) => stroke(v, c, o)).join('') + stroke(total, color('--value'), {w: 2.25});
    rows = i => [[color('--value'), num(total[i], 0) + ' EUR', 'Value'], ...reference.map(([n, v, c]) => [c, num(v[i], 0) + ' EUR', n])];
    legend = [[color('--value'), 'Value', 'line'], ...reference.map(([n, , c]) => [c, n, 'line'])];
  }
  if (labels) {
    const ends = isGain ? [['Gain', gain, color('--up-mark')]]
      : [['Value + dividends', withDividends, color('--with-dividends')], ['Value', total, color('--value')],
        ['Net invested', invested, color('--invested')], ['Dividends', dividends, color('--dividends')]];
    const placed = ends.map(([n, v, c]) => ({n, c, v: v.at(-1), at: y(v.at(-1))})).sort((a, b) => a.at - b.at);
    placed.forEach((p, i) => { p.text = i ? Math.max(p.at, placed[i - 1].text + 31) : p.at; });
    body += placed.map(p => `<circle cx="${x(dates.length - 1)}" cy="${p.at}" r="4" fill="${p.c}" stroke="${color('--chart-surface')}" stroke-width="2"/>`
      + (Math.abs(p.text - p.at) > 3 ? `<path d="M${x(dates.length - 1) + 5} ${p.at}L${x(dates.length - 1) + 11} ${p.text}" class="leader"/>` : '')
      + `<text class="end" x="${x(dates.length - 1) + 14}" y="${p.text + 1}">${num(p.v, 0)}</text>`
      + `<text class="tick" x="${x(dates.length - 1) + 14}" y="${p.text + 15}">${p.n}</text>`).join('');
  }
  element.innerHTML = frame(width, height, `${view} of the portfolio, ${period}`, body)
    + (legend.length ? `<div class="legend">${legend.map(([c, n, k]) => `<span><i class="${k}" style="background:${c}"></i>${n}</span>`).join('')}</div>` : '');
  crosshair(element, dates, x, top, bottom, rows);
}

function donut(element, size = 220) {
  const outer = size / 2, inner = outer * .6, gap = 2 / outer;
  let angle = -Math.PI / 2;
  const point = (r, a) => `${(outer + r * Math.cos(a)).toFixed(2)} ${(outer + r * Math.sin(a)).toFixed(2)}`;
  const body = DATA.holdings.map(h => {
    const from = angle + gap / 2, to = angle += h.weight * 2 * Math.PI, end = to - gap / 2, large = h.weight > .5 ? 1 : 0;
    return `<path d="M${point(outer, from)}A${outer} ${outer} 0 ${large} 1 ${point(outer, end)}L${point(inner, end)}A${inner} ${inner} 0 ${large} 0 ${point(inner, from)}Z"`
      + ` fill="${stockColor(element, h.symbol)}"><title>${h.name}: ${num(h.value)} EUR, ${pct(h.weight, 1)}</title></path>`;
  }).join('');
  element.innerHTML = frame(size, size, 'Share of each holding in the value', body)
    + `<ul class="shares">${DATA.holdings.map(h => `<li><i style="background:${stockColor(element, h.symbol)}"></i>${h.symbol}<b>${pct(h.weight, 1)}</b></li>`).join('')}</ul>`;
}

const HELP = {
  dayChange: 'Change on the valuation date against the previous trading day',
  gain: 'Change in value plus dividends collected, not counting purchases and sales in the period',
  totalGain: 'Value plus dividends collected minus net invested',
  netInvested: 'Purchases minus sales. Scrip shares count as 0',
  collected: 'Cash dividends since your first purchase, before withholding tax',
  yield: 'Cash dividends of the last 12 months relative to the value',
  moneyWeighted: 'The annual rate of your actual cash flows (XIRR): purchases and sales are not growth, cash dividends are',
  onInvested: 'Gain relative to the net invested',
  gainColumn: "Price against average cost, in the ticker's currency. Leaves out currency changes and dividends",
};

/** Fills every [data-fig] with the figure of that name for the period. */
function fillFigures(period) {
  const p = DATA.periods[period], eur = v => num(v) + ' EUR', seur = v => signed(v) + ' EUR';
  const figures = {
    value: [eur(F.value)], valueBare: [num(F.value)], dayChange: [seur(F.dayChange), F.dayChange], dayPct: [spct(F.dayPct), F.dayPct],
    gain: [seur(p.gain), p.gain], gainPct: [spct(p.gainPct), p.gainPct], periodDividends: [eur(p.dividends)],
    totalGain: [seur(F.totalGain), F.totalGain], totalGainPct: [spct(F.totalGainPct), F.totalGainPct],
    growth12: [spct(F.growth12), F.growth12], growthAnnual: [spct(F.growthAnnual), F.growthAnnual],
    invested12: [spct(F.invested12), F.invested12], investedAnnual: [spct(F.investedAnnual), F.investedAnnual],
    netInvested: [eur(F.netInvested)], collected: [eur(F.collected)], yield: [pct(F.yield_)],
    scripValue: [seur(F.scripValue)], purchasedGain: [seur(F.purchasedGain)], collectedPart: [seur(F.collected)], realizedGain: [seur(F.realizedGain)],
    period: [period], dayDate: [day(F.asOf, {day: 'numeric', month: 'short'})], since: [day(F.since)],
    asOf: [`Values as of ${day(F.asOf)}, the latest date with prices for all your stocks. Newer prices are waiting for ${F.waiting.join(', ')}.`],
  };
  $$('[data-fig]').forEach(e => {
    const [text, sign] = figures[e.dataset.fig];
    e.textContent = text;
    if (sign != null) { e.classList.toggle('up', sign >= 0); e.classList.toggle('down', sign < 0); }
  });
  $$('[data-help]').forEach(e => { if (!e.childElementCount) e.innerHTML = help(HELP[e.dataset.help]); });
}

function treemap(items, width, height) {  // squarified; items sorted by size, largest first
  const total = items.reduce((s, i) => s + i.size, 0), out = [];
  let x = 0, y = 0, w = width, h = height, rest = items.map(i => ({...i, area: i.size / total * width * height}));
  while (rest.length) {
    const side = Math.min(w, h);
    const worst = row => { const s = row.reduce((a, r) => a + r.area, 0); return Math.max(...row.map(r => Math.max(side ** 2 * r.area / s ** 2, s ** 2 / (side ** 2 * r.area)))); };
    let row = [rest[0]];
    while (row.length < rest.length && worst([...row, rest[row.length]]) <= worst(row)) row.push(rest[row.length]);
    const thick = row.reduce((a, r) => a + r.area, 0) / side;
    let offset = 0;
    for (const r of row) {
      const long = r.area / thick;
      out.push(w >= h ? {...r, x, y: y + offset, w: thick, h: long} : {...r, x: x + offset, y, w: long, h: thick});
      offset += long;
    }
    if (w >= h) { x += thick; w -= thick; } else { y += thick; h -= thick; }
    rest = rest.slice(row.length);
  }
  return out;
}

// ---- Tickers ----
const byName = Object.keys(DATA.tickers).sort();
const owned = byName.filter(s => DATA.tickers[s].shares > 0), observed = byName.filter(s => !(DATA.tickers[s].shares > 0));
const requested = new URLSearchParams(location.search).get('t');
const SYMBOL = DATA.tickers[requested] ? requested : owned[0];

const tickerRow = (symbol, removable) => `<li><a href="tickers.html?t=${symbol}" title="${DATA.tickers[symbol].name}"${symbol === SYMBOL ? ' aria-current="true"' : ''}>`
  + `<span>${symbol}</span>${delta(DATA.tickers[symbol].change)}</a>`
  + (removable ? `<button type="button" class="remove" aria-label="Stop following ${symbol}" title="Stop following ${symbol}">×</button>` : '') + '</li>';

/** The two lists, closed at first (WAT-12). Only tickers under observation can be removed (WAT-09). */
function tickerLists(element) {
  element.innerHTML = [['My tickers', owned], ['Observation', observed]].map(([title, symbols]) =>
    `<details class="tickers"><summary>${title} (${symbols.length})</summary><ul>${symbols.map(s => tickerRow(s, symbols === observed)).join('')}</ul></details>`).join('');
}

function bars(symbol, period) {
  const t = DATA.tickers[symbol], n = t.close.length, today = new Date(TODAY + 'T00:00Z'), start = new Date(today);
  const months = {'1M': 1, '3M': 3, '6M': 6, '1Y': 12, '2Y': 24, '5Y': 60, '10Y': 120}[period];
  if (months) start.setUTCMonth(start.getUTCMonth() - months);
  else if (period === 'YTD') start.setUTCMonth(0, 1);
  else start.setUTCFullYear(1900);
  const from = DATA.dates.findIndex(d => d >= start.toISOString().slice(0, 10)), out = [];
  for (let i = from; i < n; i++) {
    const c = t.close[i], bar = {date: DATA.dates[i], last: i, open: (c + t.open[i]) / t.scale, high: (c + t.high[i]) / t.scale,
      low: (c + t.low[i]) / t.scale, close: c / t.scale, volume: t.volumes[i] * 1e4};
    const newWeek = !out.length || new Date(bar.date + 'T00:00Z').getUTCDay() <= new Date(DATA.dates[i - 1] + 'T00:00Z').getUTCDay();
    if (!WEEKLY.includes(period) || newWeek) { out.push(bar); continue; }
    const week = out.at(-1);
    Object.assign(week, {last: i, high: Math.max(week.high, bar.high), low: Math.min(week.low, bar.low), close: bar.close, volume: week.volume + bar.volume});
  }
  return out;
}

function average(symbol, window) {
  const t = DATA.tickers[symbol], out = [];
  let sum = 0;
  t.close.forEach((c, i) => {
    sum += c - (i >= window ? t.close[i - window] : 0);
    out.push(i >= window - 1 ? sum / window / t.scale : null);
  });
  return out;
}

function priceChart(element, symbol, {period, type, averages, height = 460}) {
  const data = bars(symbol, period), dates = data.map(b => b.date), width = element.clientWidth;
  const color = name => css(element, name);
  const smas = averages.map(n => ({n, color: color(`--sma${n}`), values: (all => data.map(b => all[b.last]))(average(symbol, n))}));
  const left = 52, right = 58, top = 10, bottom = height - 26, split = bottom - (bottom - top) * .2, priceBottom = split - 14;
  const seen = [...data.flatMap(b => type === 'Candles' ? [b.low, b.high] : [b.close]), ...smas.flatMap(s => s.values.filter(v => v != null))];
  const spread = Math.max(...seen) - Math.min(...seen), low = Math.min(...seen) - spread * .04, high = Math.max(...seen) + spread * .04;
  const slot = (width - left - right) / data.length, x = i => left + slot * (i + .5);
  const y = v => priceBottom - (priceBottom - top) * (v - low) / (high - low);
  const most = Math.max(...data.map(b => b.volume)), vy = v => bottom - (bottom - split) * v / most;
  const ticks = niceTicks(low, high, 6), digits = ticks[1] - ticks[0] < .1 ? 2 : ticks[1] - ticks[0] < 1 ? 1 : 0;
  const thick = Math.max(1, Math.min(10, slot * .66)), last = data.at(-1);
  let body = ticks.map(t => `<line class="grid" x1="${left}" x2="${width - right}" y1="${y(t)}" y2="${y(t)}"/><text class="tick" x="${left - 8}" y="${y(t) + 4}" text-anchor="end">${num(t, digits)}</text>`).join('')
    + dateTicks(dates).map(([i, label]) => `<text class="tick" x="${x(i)}" y="${height - 6}" text-anchor="middle">${label}</text>`).join('')
    + `<line class="axis" x1="${left}" x2="${width - right}" y1="${bottom}" y2="${bottom}"/><text class="tick" x="${left - 8}" y="${split + 6}" text-anchor="end">${big(most).replace(/\.\d+/, '')}</text>`
    + `<path d="${data.map((b, i) => `M${x(i).toFixed(1)} ${bottom}V${vy(b.volume).toFixed(1)}`).join('')}" stroke="${color('--volume')}" stroke-width="${thick}"/>`;
  if (type === 'Candles') {
    for (const [name, filter] of [['--up-mark', b => b.close >= b.open], ['--down-mark', b => b.close < b.open]]) {
      const each = make => data.map((b, i) => filter(b) ? make(b, x(i).toFixed(1)) : '').join('');
      body += `<path d="${each((b, px) => `M${px} ${y(b.high).toFixed(1)}V${y(b.low).toFixed(1)}`)}" stroke="${color(name)}" stroke-width="1"/>`
        + `<path d="${each((b, px) => { const o = y(b.open), c = y(b.close); return `M${px} ${o.toFixed(1)}V${(Math.abs(o - c) < 1 ? o + 1 : c).toFixed(1)}`; })}" stroke="${color(name)}" stroke-width="${thick}"/>`;
    }
  } else body += `<path d="${pathOf(data.map(b => b.close), x, y)}" fill="none" stroke="${color('--value')}" stroke-width="2" stroke-linejoin="round"/>`;
  body += smas.map(s => `<path d="${pathOf(s.values, x, y)}" fill="none" stroke="${s.color}" stroke-width="2"/>`).join('')
    + `<line class="leader" x1="${x(data.length - 1)}" x2="${width - right + 4}" y1="${y(last.close)}" y2="${y(last.close)}"/><text class="end" x="${width - right + 8}" y="${y(last.close) + 4}">${num(last.close)}</text>`;
  element.innerHTML = frame(width, height, `${symbol} price and volume, ${period}`, body)
    + `<div class="legend"><span><i class="${type === 'Candles' ? 'candle' : 'line'}"${type === 'Line' ? ` style="background:${color('--value')}"` : ''}></i>${type === 'Candles' ? 'Price (rising, falling)' : 'Close'}</span>`
    + smas.map(s => `<span><i class="line" style="background:${s.color}"></i>SMA ${s.n}</span>`).join('') + `<span><i class="box" style="background:${color('--volume')}"></i>Volume</span></div>`;
  crosshair(element, dates, x, top, bottom, i => [
    ...(type === 'Candles' ? [['transparent', num(data[i].open), 'Open'], ['transparent', num(data[i].high), 'High'], ['transparent', num(data[i].low), 'Low']] : []),
    [color('--value'), num(data[i].close), 'Close'], ...smas.map(s => [s.color, num(s.values[i]), `SMA ${s.n}`]), [color('--volume'), big(data[i].volume), 'Volume']],
    i => (WEEKLY.includes(period) ? 'Week of ' : '') + day(dates[i]));
  return data;
}

/** Fills every [data-tk] with the selected ticker's figure of that name. */
function fillTicker() {
  const t = DATA.tickers[SYMBOL], change = t.price - t.prev;
  const values = {
    name: t.name, symbol: SYMBOL, exchange: t.exchange, currency: t.currency, sector: t.sector, industry: t.industry,
    price: num(t.price), change: `${signed(change)} (${spct(change / t.prev)})`, marketCap: big(t.marketCap), pe: num(t.pe), forwardPe: num(t.forwardPe),
    yield: num(t.yield_) + '%', beta: num(t.beta), low52: num(t.low52), high52: num(t.high52), volume: big(t.volume), avgVolume: big(t.avgVolume),
    eps: num(t.eps), pb: num(t.pb), priceDate: day(t.priceDate), loaded: t.loaded,
  };
  $$('[data-tk]').forEach(e => { e.textContent = values[e.dataset.tk]; if (e.dataset.tk === 'change') e.classList.add(tone(change)); });
  document.title = `${t.name} – StockAnalyst mockup`;
}

/** Chart tab: controls, chart, period figures and table (TKD-04 to TKD-08). */
function chartTab(element, height) {
  element.innerHTML = `<div class="controls"><div class="seg" id="period" aria-label="Period"></div><div class="seg" id="type" aria-label="Chart"></div>
    <fieldset class="averages"><legend>Moving averages</legend>${[20, 50, 200].map(n => `<label><input type="checkbox" value="${n}"${n > 20 ? ' checked' : ''}>SMA ${n}</label>`).join('')}</fieldset></div>
    <div class="plot" id="price"></div><dl class="over-period" id="over"></dl>
    <details class="table"><summary>Price table</summary><div class="scroll"></div></details>`;
  const state = {period: '1Y', type: 'Candles'};
  const draw = () => {
    const averages = $$('.averages input:checked', element).map(i => +i.value);
    const data = priceChart($('#price', element), SYMBOL, {...state, averages, height});
    const highest = Math.max(...data.map(b => b.high)), lowest = Math.min(...data.map(b => b.low)), change = data.at(-1).close / data[0].close - 1;
    $('#over', element).innerHTML = `<div><dt>Return over ${state.period}</dt><dd>${delta(change)}</dd></div><div><dt>High</dt><dd>${num(highest)}</dd></div>`
      + `<div><dt>Low</dt><dd>${num(lowest)}</dd></div><div><dt>Last close, ${day(DATA.dates[data.at(-1).last])}</dt><dd>${num(data.at(-1).close)}</dd></div>`;
    $('.table .scroll', element).innerHTML = `<table><thead><tr><th>Date</th><th>Open</th><th>High</th><th>Low</th><th>Close</th><th>Volume</th></tr></thead><tbody>${[...data].reverse().map(b =>
      `<tr><td>${day(b.date)}</td>${[b.open, b.high, b.low, b.close].map(v => `<td>${num(v)}</td>`).join('')}<td>${count(b.volume)}</td></tr>`).join('')}</tbody></table>`;
  };
  segmented($('#period', element), PERIODS, '1Y', v => { state.period = v; draw(); });
  segmented($('#type', element), ['Candles', 'Line'], 'Candles', v => { state.type = v; draw(); });
  $('.averages', element).onchange = draw;
  draw();
  onResize(draw);
}

const alertOf = symbol => DATA.alerts.find(a => a.symbol === symbol);
const mark = met => met == null ? '<span class="mark none" title="Not enough data">–</span>'
  : met ? '<span class="mark met" title="Met">✓</span>' : '<span class="mark unmet" title="Not met">×</span>';
const criteriaList = (alert, group) => `<ul class="criteria">${alert.criteria.filter(c => c.group === group).map(c =>
  `<li>${mark(c.met)}<div><b>${c.name}</b><span>${c.detail}</span></div></li>`).join('')}</ul>`;
const VERDICTS = {'all criteria met': 'all', 'fundamentals met, timing signals pending': 'pending', 'fundamentals not met': 'not'};
const verdict = alert => `<span class="verdict ${VERDICTS[alert.verdict]}">${capital(alert.verdict)}</span>`;
const DISCLAIMER = 'A mechanical check of your criteria, not investment advice.';

function technicalTab(element) {
  const {signals: s, risk: r, ...text} = DATA.tickers[SYMBOL].technical, alert = alertOf(SYMBOL);
  const item = (label, value, note) => `<div><dt>${label}</dt><dd>${value}</dd><p>${note}</p></div>`;
  element.innerHTML = `<dl class="signals">${[
    item('Trend', capital(s.trend), `SMA 50 ${num(s.sma50)}, SMA 200 ${num(s.sma200)}`), item('RSI 14', num(s.rsi, 1), capital(s.rsi_zone)),
    item('ADX 14', num(s.adx, 1), capital(s.adx_strength)), item('EMA 12/26', capital(s.ema_signal), `Crossed ${s.ema_cross_days} trading days ago`),
    item('Bollinger', capital(s.bb_position), `Bands ${num(s.bb_lower)} to ${num(s.bb_upper)}`), item('12-month technical target', num(s.target), `${spct(s.target / s.price - 1, 1)} from the price`)].join('')}</dl>
    <div class="reading"><p>${text.summary}</p>${text.key_risk ? `<p><b>Key risk:</b> ${text.key_risk}</p>` : ''}${text.catalyst ? `<p><b>Catalyst:</b> ${text.catalyst}</p>` : ''}</div>
    <h3>Dividend value criteria ${verdict(alert)}</h3><div class="two"><div><h4>Fundamentals, all needed</h4>${criteriaList(alert, 'fundamental')}</div><div><h4>Timing, at least 2 of 4</h4>${criteriaList(alert, 'timing')}</div></div>
    <h3>Risk over the last 12 months</h3><dl class="over-period">${[['Return', spct(r.annual_return, 1)], ['Volatility', pct(r.volatility, 1)], ['Sharpe ratio', num(r.sharpe)], ['Sortino ratio', num(r.sortino)], ['Max drawdown', pct(r.max_drawdown, 1)], ['Avg drawdown', num(r.avg_drawdown_days, 0) + ' days']]
      .map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl><p class="note">${DISCLAIMER} The indicator chart is not drawn in this mockup.</p>`;
}

const TICKER_TABS = ['Chart', 'Technical', 'Profile', 'Financials', 'Dividends', 'Analysts', 'Holders', 'News'];
const notDrawn = name => `<p class="not-drawn">The ${name} tab is not drawn in this mockup.</p>`;
function tickerTabs(bar, panel, height) {
  const show = name => {
    clearResize();
    if (name === 'Chart') chartTab(panel, height);
    else if (name === 'Technical') technicalTab(panel);
    else panel.innerHTML = notDrawn(name);
  };
  tabs(bar, TICKER_TABS, show);
  show('Chart');
}

/** Value tab next to the two that are not drawn. */
function portfolioTabs(bar, panel) {
  const other = document.createElement('div');
  other.hidden = true;
  panel.after(other);
  tabs(bar, ['Value', 'Transactions', 'Dividends'], name => {
    panel.hidden = name !== 'Value';
    other.hidden = name === 'Value';
    other.innerHTML = notDrawn(name);
  });
}

let resizeHandlers = [], resizeTimer;
const onResize = f => resizeHandlers.push(f);
const clearResize = () => { resizeHandlers = []; };
addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => resizeHandlers.forEach(f => f()), 80); });
