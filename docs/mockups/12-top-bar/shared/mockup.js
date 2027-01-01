// The pages, texts and behaviour shared by the three mockups. Each index.html brings its own frame(), which places the
// controls. The companies and prices are the invented ones of docs/mockups/03-map-redesign. Nothing is sent or downloaded.
const parameters = new URLSearchParams(location.search);
const state = {
  language: parameters.get('language') === 'es' ? 'es' : 'en',
  page: parameters.get('page') ?? 'portfolio',
  tab: parameters.get('tab') ?? 'value',
  ticker: 'BCLH.MC',
  empty: parameters.has('empty'), // without transactions there is nothing to export
  fails: parameters.has('fails'),
  exporting: null,
  result: null,
  menuOpen: false,
  copilotOpen: parameters.has('copilot'),
};

const F = DATA.figures;
const LANGUAGES = {en: 'English', es: 'Español'};
const FORMATS = {csv: 'CSV', xlsx: 'Excel', pdf: 'PDF'};
const L = (english, spanish) => (state.language === 'es' ? spanish : english);

// ---- Figures and dates, as LAN-03 and LAN-05 ----
const number = (value, digits = 2) =>
  value.toLocaleString(L('en-GB', 'es-ES'), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    useGrouping: 'always',
  });
const general = value => value.toLocaleString(L('en-GB', 'es-ES'), {maximumFractionDigits: 4, useGrouping: 'always'});
const plus = value => (value >= 0 ? '+' : '');
const percent = (value, digits = 2) => `${number(value * 100, digits)}${L('', '\u00a0')}%`;
const signedPercent = (value, digits = 2) => plus(value) + percent(value, digits);
const money = value => `${number(value)} EUR`;
const signedMoney = value => plus(value) + money(value);
const day = date => {
  const [year, month, dayOfMonth] = date.split('-').map(Number);
  const months = L('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec', 'ene feb mar abr may jun jul ago sep oct nov dic');
  return `${dayOfMonth} ${months.split(' ')[month - 1]} ${year}`;
};
const change = rate => `<span class="${rate >= 0 ? 'green' : 'red'}">${signedPercent(rate)}</span>`;

// ---- Icons: those of the app, and three new ones ----
const SHAPES = {
  portfolio: 'M12 3a9 9 0 1 0 9 9h-6a3 3 0 1 1-3-3zM15 3.6V9h5.4A9 9 0 0 0 15 3.6z',
  tickers: 'M3 18l5-6 4 3 5-8 4 4M3 21h18',
  alerts: 'M6 17V11a6 6 0 1 1 12 0v6l1.5 2h-15zM10 21h4',
  profile: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 20c0-3.5 3.5-5 8-5s8 1.5 8 5z',
  close: 'M6 6l12 12M18 6L6 18',
  menu: 'M4 7h16M4 12h16M4 17h16',
  copilot: 'M12 3l1.9 5.6 5.6 1.9-5.6 1.9L12 18l-1.9-5.6-5.6-1.9 5.6-1.9zM19 16v5M16.5 18.5h5',
  export: 'M12 4v11M7 10.5l5 5 5-5M4 20h16',
  language: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c5 5 5 13 0 18M12 3c-5 5-5 13 0 18',
  open: 'M5 9l7 7 7-7',
  check: 'M5 13l5 5 9-11',
};
const icon = (name, small = false) =>
  `<svg class="icon${small ? ' small' : ''}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
    stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${SHAPES[name]}"/></svg>`;

// ---- The controls that the redesign moves ----
const exportTitle = () => L('Export', 'Exportar');
const languageTitle = () => L('Language', 'Idioma');
const preparing = () => L(`Preparing the ${FORMATS[state.exporting]} file…`, `Preparando el archivo ${FORMATS[state.exporting]}…`);
const unprotected = () =>
  L(
    "The files have your financial data and aren't protected: keep them somewhere safe.",
    'Los archivos tienen tus datos financieros y no están protegidos: guárdalos en un lugar seguro.',
  );
const nothingToExport = () => L('There are no transactions to export.', 'No hay operaciones que exportar.');

function menu(name, label, content, accessibleName) {
  return `<div class="menu ${name}-menu">
    <button type="button" class="button" data-menu="${name}" aria-expanded="false" aria-label="${accessibleName}">${label}</button>
    <div class="menu-list" id="${name}-list" hidden>${content}</div></div>`;
}

/** Export as one button that opens the three formats, with the notice that EXP-01 asks for. */
function exportMenu() {
  const about = {
    csv: L('Transactions and marked dividends', 'Operaciones y dividendos marcados'),
    xlsx: L('Overview, holdings and transactions', 'Resumen, posiciones y operaciones'),
    pdf: L("A report to read. It can't be imported", 'Un informe para leer. No se puede importar'),
  };
  const formats = Object.entries(FORMATS)
    .map(([format, name]) => `<button type="button" data-export="${format}">${name}<small>${about[format]}</small></button>`)
    .join('');
  const content = state.empty
    ? `<p class="caption">${nothingToExport()}</p>`
    : `${formats}<hr><p class="caption">${unprotected()}</p>`;
  const label = `${icon('export')}<span class="label">${state.exporting ? preparing() : exportTitle()}</span>${icon('open', true)}`;
  const button = menu('export', label, content, state.exporting ? preparing() : exportTitle());
  return state.exporting ? button.replace('data-menu="export"', 'data-menu="export" disabled') : button;
}

/** Each language by its own name, so that whoever reads only that one finds it. */
function languageMenu(label) {
  const languages = Object.entries(LANGUAGES)
    .map(
      ([code, name]) =>
        `<button type="button" role="radio" aria-checked="${code === state.language}" lang="${code}" data-language="${code}">
          ${name}${code === state.language ? icon('check') : ''}</button>`,
    )
    .join('');
  const accessibleName = `${languageTitle()}: ${LANGUAGES[state.language]}`;
  return menu('language', label, `<div role="radiogroup" aria-label="${languageTitle()}" style="display:grid">${languages}</div>`, accessibleName);
}
const languageLabel = () =>
  `${icon('language')}<span class="label">${LANGUAGES[state.language]}</span><span class="code">${state.language.toUpperCase()}</span>${icon('open', true)}`;

const copilotButton = () =>
  `<button type="button" class="button copilot-button" data-do="copilot" aria-expanded="${state.copilotOpen}" aria-label="Copilot">
    ${icon('copilot')}<span class="label">Copilot</span></button>`;
const menuButton = () =>
  `<button type="button" class="menu-button" data-do="open-menu" aria-label="${L('Open menu', 'Abrir el menú')}">${icon('menu')}</button>`;

/** What happened with the last export, below the bar, so that it is seen on any page. */
function exportResult() {
  if (!state.result) return '';
  const texts = {
    error: L('The app is not responding. Check that it is running and try again.', 'La aplicación no responde. Comprueba que está en marcha y vuelve a intentarlo.'),
    success: L(
      'Mockup: here the browser would save stockanalyst-2026-12-24. The app says nothing more, as today.',
      'Maqueta: aquí el navegador guardaría stockanalyst-2026-12-24. La aplicación no dice nada más, como hoy.',
    ),
  };
  return `<div class="export-result"><div class="message ${state.result}" role="status">${texts[state.result]}
    <button type="button" class="help" data-do="forget-result" aria-label="${L('Close', 'Cerrar')}">${icon('close')}</button></div></div>`;
}

// ---- What the frames share with today's app ----
const pageNames = () => ({
  portfolio: L('My portfolio', 'Mi cartera'),
  tickers: L('My tickers', 'Mis tickers'),
  alerts: L('Alerts', 'Alertas'),
  profile: L('My profile', 'Mi perfil'),
});
const navigation = (pages = ['portfolio', 'tickers', 'alerts', 'profile']) =>
  `<nav class="navigation" aria-label="${L('Pages', 'Páginas')}">${pages
    .map(
      page =>
        `<a href="#" data-page="${page}" ${page === state.page ? 'aria-current="page"' : ''}>${icon(page)}${pageNames()[page]}</a>`,
    )
    .join('')}</nav>`;
const closeMenuButton = () =>
  `<button type="button" class="close-button" data-do="close-menu" aria-label="${L('Close menu', 'Cerrar el menú')}">${icon('close')}</button>`;
const signedInAs = () => L(`Signed in as ${DATA.user}`, `Sesión iniciada como ${DATA.user}`);
const logOutButton = () => `<button type="button" class="button">${L('Log out', 'Cerrar sesión')}</button>`;
const sidebarOfToday = () =>
  `<aside>${closeMenuButton()}${navigation()}<hr><div class="stack"><p class="caption">${signedInAs()}</p><div>${logOutButton()}</div></div>
    ${sideFigures() && `<hr>${sideFigures()}`}</aside>`;
const appClasses = () => `app${state.menuOpen ? ' menu-open' : ''}${state.copilotOpen ? ' copilot-open' : ''}`;
const copilotPanel = () =>
  `<section class="copilot" aria-label="Copilot" ${state.copilotOpen ? '' : 'hidden'}>
    <div class="copilot-title"><h2>Copilot</h2><button type="button" class="button" data-do="copilot" aria-label="${L('Close Copilot', 'Cerrar Copilot')}">${icon('close')}</button></div>
    <div class="conversation"><p class="caption">${L('Ask about your portfolio or your tickers.', 'Pregunta por tu cartera o tus tickers.')}</p></div>
    <div class="question-form"><textarea placeholder="${L('Ask the Copilot', 'Pregunta a Copilot')}" aria-label="${L('Question', 'Pregunta')}"></textarea></div></section>`;

function metric(label, value, rate) {
  const delta =
    rate === undefined ? '' : `<div class="metric-delta ${rate >= 0 ? 'up' : 'down'}">${signedPercent(rate)}</div>`;
  return `<div class="metric"><div class="metric-label">${label}</div><div class="metric-value">${value}</div>${delta}</div>`;
}
const metrics = items => `<div class="metrics">${items.map(item => metric(...item)).join('')}</div>`;
const mainFigure = (label, value) => `<div class="main-figure">${metric(label, value)}</div>`;

/** The figures of the page in the sidebar; none in My profile, nor in an empty portfolio. */
function sideFigures() {
  if (state.page === 'portfolio' && !state.empty) {
    const year = DATA.periods['1Y'];
    return (
      mainFigure(L('Value', 'Valor'), money(F.value)) +
      metrics([
        [L('Day change (23 Dec)', 'Cambio del día (23 dic)'), signedMoney(F.dayChange), F.dayPct],
        [L('Gain (1Y)', 'Ganancia (1A)'), signedMoney(year.gain), year.gainPct],
        [L('Dividends (1Y)', 'Dividendos (1A)'), money(year.dividends)],
      ]) +
      '<hr>' +
      metrics([
        [L('Total gain', 'Ganancia total'), signedMoney(F.totalGain), F.totalGainPct],
        [L('Net invested', 'Inversión neta'), money(F.netInvested)],
        [L('Dividends collected', 'Dividendos cobrados'), money(F.collected)],
        [L('Dividend yield', 'Rentabilidad por dividendo'), percent(F.yield_)],
      ]) +
      '<hr>' +
      metrics([
        [L('Growth (last 12 months)', 'Crecimiento (últimos 12 meses)'), signedPercent(F.growth12)],
        [L('Annualized growth', 'Crecimiento anualizado'), signedPercent(F.growthAnnual)],
      ])
    );
  }
  if (state.page === 'tickers') {
    const {price, currency, change: rate, low52, high52, yield_, pe} = DATA.tickers[state.ticker];
    return (
      tickerLists() +
      '<hr>' +
      mainFigure(L('Price', 'Precio'), `${number(price)} ${currency}`) +
      metrics([
        [L('Day', 'Día'), change(rate)],
        [L('Dividend yield', 'Rentabilidad por dividendo'), percent(yield_ / 100)],
        [L('52-week low', 'Mínimo de 52 semanas'), number(low52)],
        [L('52-week high', 'Máximo de 52 semanas'), number(high52)],
        [L('P/E (trailing)', 'PER'), number(pe, 1)],
      ])
    );
  }
  if (state.page === 'alerts') {
    const all = DATA.alerts.filter(({verdict}) => verdict === 'all criteria met').length;
    return (
      mainFigure(L('All criteria met', 'Cumplen todos los criterios'), all) +
      metrics([
        [L('Entry signal', 'Señal de compra'), DATA.alerts.filter(({entry}) => entry).length],
        [L('Tickers checked', 'Tickers comprobados'), DATA.alerts.length],
      ])
    );
  }
  return '';
}

function tickerLists() {
  const held = DATA.holdings.map(({symbol}) => symbol);
  const others = Object.keys(DATA.tickers).filter(symbol => !held.includes(symbol));
  const list = (title, symbols) =>
    `<h4>${title} (${symbols.length})</h4>${symbols
      .map(
        symbol =>
          `<div class="ticker-row"><button type="button" class="button ticker-button" data-ticker="${symbol}" aria-pressed="${symbol === state.ticker}">${symbol}</button></div>`,
      )
      .join('')}`;
  return `<div class="stack" style="gap:6px">${list(L('My tickers', 'Mis tickers'), held)}${list(L('Observation', 'En observación'), others)}</div>`;
}

// ---- Pages ----
const pageTitle = () => (state.page === 'tickers' ? DATA.tickers[state.ticker].name : pageNames()[state.page]);
const valueLine = () =>
  state.page === 'portfolio' && !state.empty
    ? `<p class="caption"><strong>${money(F.value)}</strong> · ${L(
        `Values as of ${day(F.asOf)}, the latest date with prices for all your stocks`,
        `Valores a ${day(F.asOf)}, la última fecha con precios de todas tus acciones`,
      )}</p>`
    : '';
const portfolioTabs = () => {
  const names = {value: L('Value', 'Valor'), transactions: L('Transactions', 'Operaciones'), dividends: L('Dividends', 'Dividendos')};
  return `<div class="tabs" role="tablist">${Object.entries(names)
    .map(([tab, name]) => `<button type="button" role="tab" data-tab="${tab}" aria-selected="${tab === state.tab}">${name}</button>`)
    .join('')}</div>`;
};

/** The page as today, without its title and tabs, which a frame can place elsewhere. */
function pageContent() {
  if (state.page === 'portfolio') return {value: valueTab, transactions: transactionsTab, dividends: notDrawn}[state.tab]();
  return {tickers: tickerPage, alerts: alertsPage, profile: profilePage}[state.page]();
}
const wholePage = () =>
  `<div class="stack"><h1>${pageTitle()}</h1>${valueLine()}${state.page === 'portfolio' ? portfolioTabs() : ''}${pageContent()}</div>`;
const notDrawn = () => `<p class="not-drawn">${L("This tab doesn't change, so it isn't drawn.", 'Esta pestaña no cambia, así que no está dibujada.')}</p>`;

function choice(label, options, selected) {
  return `<div class="field"><div class="field-label">${label}</div><div class="choice">${options
    .map(option => `<label><input type="radio" disabled ${option === selected ? 'checked' : ''}><span>${option}</span></label>`)
    .join('')}</div></div>`;
}

function valueTab() {
  if (state.empty)
    return `<div class="message info">${L(
      'Your portfolio is empty. Record the stocks you have bought in the Transactions tab.',
      'Tu cartera está vacía. Registra las acciones que has comprado en la pestaña Operaciones.',
    )}</div>`;
  const year = L('1Y', '1A');
  const periods = L('1M 3M 6M YTD 1Y 2Y 5Y 10Y Max', '1M 3M 6M Este_año 1A 2A 5A 10A Máx.').split(' ').map(name => name.replace('_', ' '));
  const headers = [
    'Ticker',
    ...L('Shares|Average cost|Price|Value (EUR)|Weight|Gain|Day', 'Acciones|Coste medio|Precio|Valor (EUR)|Peso|Ganancia|Día').split('|'),
    year,
  ];
  return `${choice(L('Period', 'Periodo'), periods, year)}
    <div class="row">${choice(L('Colour by', 'Color según'), L('Day Period Gain', 'Día Periodo Ganancia').split(' '), L('Day', 'Día'))}
      <div class="map-scale">${percent(-0.02, 0)}<i style="background:linear-gradient(90deg,#b8432f,#4c5172,#14796a)"></i>${signedPercent(0.02, 0)}</div></div>
    <div class="holdings-map" id="map"></div>
    <figure class="chart line-chart"><figcaption>${L('Value of your stocks (EUR)', 'Valor de tus acciones (EUR)')}</figcaption><div id="chart"></div></figure>
    <div class="wide-table"><table class="list"><thead><tr>${headers.map(name => `<th scope="col">${name}</th>`).join('')}</tr></thead><tbody>${DATA.holdings
      .map(
        h => `<tr><td><strong>${h.symbol}</strong><div class="muted">${h.name}</div></td><td>${general(h.shares)}</td>
          <td>${number(h.avgCost)} ${h.currency}</td><td>${number(h.price)} ${h.currency}</td><td>${number(h.value)}</td><td>${percent(h.weight, 1)}</td>
          <td>${change(h.gain)}</td><td>${change(h.day)}</td><td>${change(DATA.periods['1Y'].returns[h.symbol])}</td></tr>`,
      )
      .join('')}</tbody></table></div>`;
}

const TRANSACTIONS = [
  ['2026-06-08', 'HBFN.L', 'buy', 80, 1727.325],
  ['2026-02-09', 'CDRW', 'equity', 50, 59.1],
  ['2025-08-04', 'NORT.MC', 'buy', 18, 13.37],
  ['2025-03-17', 'TRMT.MC', 'buy', 90, 20.84],
  ['2024-05-13', 'BCLH.MC', 'buy', 900, 4.73],
  ['2024-02-19', 'OLMT.MC', 'sell', 700, 5.38],
  ['2023-04-24', 'TRMT.MC', 'buy', 210, 27.32],
  ['2023-02-06', 'NORT.MC', 'scrip', 24, 11.66],
  ['2022-10-17', 'HBFN.L', 'buy', 220, 1697],
  ['2022-04-04', 'OLMT.MC', 'buy', 700, 4.96],
  ['2022-03-14', 'LMSA.PA', 'buy', 45, 64.92],
  ['2021-09-20', 'BCLH.MC', 'buy', 1500, 4.54],
  ['2021-05-10', 'CDRW', 'buy', 120, 34.86],
  ['2021-02-15', 'NORT.MC', 'buy', 600, 10.35],
];

/** Export has gone from the title of the history; Import stays, as it opens its panel right below. */
function transactionsTab() {
  const types = {
    buy: `<span class="green">${L('Buy', 'Compra')}</span>`,
    sell: `<span class="red">${L('Sell', 'Venta')}</span>`,
    equity: `<span class="blue">${L('Company equity', 'Plan de acciones')}</span>`,
    scrip: '<span class="violet">Scrip</span>',
  };
  const recorded = state.empty ? [] : TRANSACTIONS;
  const field = (label, placeholder) =>
    `<label class="field"><span class="field-label">${label}</span><input placeholder="${placeholder}"></label>`;
  const headers = L('Date|Ticker|Type|Shares|Price|Amount', 'Fecha|Ticker|Tipo|Acciones|Precio|Importe').split('|');
  const rows = recorded.map(
    ([date, symbol, type, shares, price]) => `<tr><td>${date}</td><td><strong>${symbol}</strong></td><td>${types[type]}</td><td>${general(shares)}</td>
      <td>${number(price, 4)}</td><td>${number(shares * price)}</td><td><div class="row-actions"><button type="button" class="button">${L('Change type', 'Cambiar tipo')}</button>
      <button type="button" class="button">${L('Delete', 'Eliminar')}</button></div></td></tr>`,
  );
  return `<p class="caption">${L(
    'Record your purchases and sales; your holdings, average cost, gains and dividends are calculated from them.',
    'Registra tus compras y ventas; tus posiciones, coste medio, ganancias y dividendos se calculan a partir de ellas.',
  )}</p>
    <div class="transaction-form">${field('Ticker', L('e.g. TEF.MC', 'p. ej. TEF.MC'))}
      <label class="field"><span class="field-label">${L('Type', 'Tipo')}</span><select><option>${L('Buy', 'Compra')}</option></select></label>
      ${field(L('Date', 'Fecha'), '2026-12-24')}${field(L('Shares', 'Acciones'), L('e.g. 100', 'p. ej. 100'))}${field(L('Price per share', 'Precio por acción'), L("Day's close", 'Cierre del día'))}
      <button type="button" class="button primary">${L('Record', 'Registrar')}</button></div>
    <div class="history-title"><h4>${L('Transaction history', 'Historial de operaciones')} (${recorded.length})</h4>
      <button type="button" class="button">${L('Import', 'Importar')}</button></div>
    ${
      rows.length
        ? `<div class="wide-table"><table class="list"><thead><tr>${headers.map(name => `<th scope="col">${name}</th>`).join('')}<th></th></tr></thead><tbody>${rows.join('')}</tbody></table></div>`
        : `<p>${L('No transactions yet.', 'Todavía no hay operaciones.')}</p>`
    }`;
}

function tickerPage() {
  const {exchange, currency, sector} = DATA.tickers[state.ticker];
  const names = L(
    'Chart Technical Profile Financials Dividends Analysts Holders News',
    'Gráfico Técnico Perfil Cuentas Dividendos Analistas Accionistas Noticias',
  ).split(' ');
  return `<p class="caption">${state.ticker} · ${exchange} · ${currency} · <span lang="en">${sector}</span></p>
    <div class="tabs">${names.map((name, i) => `<button type="button" aria-selected="${!i}">${name}</button>`).join('')}</div>
    <figure class="chart line-chart"><figcaption>${L('Price', 'Precio')} (${currency})</figcaption><div id="chart"></div></figure>`;
}

function alertsPage() {
  const levels = [0, 1, 2, 3, 4];
  const cells = [...levels].reverse().map(
    fundamentals =>
      `<span class="level">${fundamentals}</span>` +
      levels
        .map(timing => {
          const kind = timing < 2 ? '' : fundamentals === 4 ? ' all' : ' signal';
          const placed = DATA.alerts.filter(alert => alert.timing === timing && alert.fundamentals === fundamentals);
          return `<div class="cell${kind}">${placed.map(({symbol, entry}) => `<button type="button" class="ticker${entry ? ' entry' : ''}">${symbol}</button>`).join('')}</div>`;
        })
        .join(''),
  );
  const ranking = DATA.alerts.slice(0, 6).map(
    ({symbol, entry, timing, fundamentals}, index) => `<div class="alert-row${entry ? ' entry' : ''}"><span class="muted">${index + 1}</span>
      <div><strong>${symbol}</strong><div class="caption">${L(`${timing}/4 timing, ${fundamentals}/4 fundamentals`, `${timing}/4 señales, ${fundamentals}/4 fundamentales`)}</div></div>
      <button type="button" class="button">${L('Open', 'Abrir')}</button></div>`,
  );
  return `<div class="alerts"><div class="alerts-grid"><p>${L('Fundamentals met', 'Fundamentales cumplidos')}</p>
      <div class="cells" style="grid-template-columns:auto repeat(5,minmax(0,1fr));grid-template-rows:repeat(5,minmax(84px,auto)) auto">${cells.join('')}<span></span>${levels.map(level => `<span class="level">${level}</span>`).join('')}</div>
      <p class="across">${L('Timing signals met', 'Señales de entrada cumplidas')}</p></div>
    <div class="stack"><h3>${L('Ranking', 'Clasificación')}</h3>${ranking.join('')}</div></div>`;
}

/** Without the choice of language, which is now at the top of every page. */
function profilePage() {
  const account = [
    [L('Name', 'Nombre'), DATA.user],
    [L('Email', 'Correo'), 'investor@example.com'],
    [L('Member since', 'Miembro desde'), '2021-02-15'],
    [L('Signed in', 'Último inicio de sesión'), '2026-12-24 09:12'],
  ];
  return `<dl class="card account">${account.map(([label, value]) => `<div><dt class="caption">${label}</dt><dd>${value}</dd></div>`).join('')}</dl>
    <p class="caption">${L('You are signed in with your Google account. Your name and email come from Google.', 'Has iniciado sesión con tu cuenta de Google. Tu nombre y tu correo vienen de Google.')}</p>`;
}

/** A visitor chooses the language in the same corner as a customer. */
const signInPage = control =>
  `<div class="app alone"><div class="content"><header class="top-bar">${control}</header><main class="stack"><h1>StockAnalyst</h1>
    <p>${L('Sign in to keep your own list of stocks and browse their prices, financials, dividends and news.', 'Inicia sesión para tener tu propia lista de acciones y consultar sus precios, cuentas, dividendos y noticias.')}</p>
    <div><button type="button" class="button primary" data-page="portfolio">${L('Sign in with Google', 'Iniciar sesión con Google')}</button></div></main></div></div>`;

// ---- Drawings ----
function drawMap() {
  const map = document.getElementById('map');
  if (!map) return;
  const gap = 4;
  map.innerHTML = treemap(DATA.holdings.map(holding => ({holding, size: holding.value})), map.clientWidth + gap, map.clientHeight + gap)
    .map(({holding: {symbol, name, value, weight, day: rate}, x, y, width, height}) => {
      const strength = Math.min(Math.abs(rate) / 0.02, 1) * 100;
      const size = width < 110 || height < 70 ? 'tiny' : width < 230 || height < 150 ? 'small' : '';
      return `<button type="button" class="${size}" style="left:${x}px;top:${y}px;width:${width - gap}px;height:${height - gap}px;
        background:color-mix(in srgb, ${rate > 0 ? '#14796a' : '#b8432f'} ${strength}%, #4c5172)"><span class="symbol">${symbol}</span>
        ${size ? '' : `<span class="name">${name}</span>`}<span class="change">${signedPercent(rate)}</span>${size ? '' : `<span class="value">${money(value)}, ${percent(weight, 1)}</span>`}</button>`;
    })
    .join('');
}

/** Squarified, as frontend/src/charts/treemap.ts. */
function treemap(tiles, width, height) {
  const sum = values => values.reduce((total, value) => total + value, 0);
  const worst = (areas, side) => Math.max(...areas.map(area => Math.max((side ** 2 * area) / sum(areas) ** 2, sum(areas) ** 2 / (side ** 2 * area))));
  const total = sum(tiles.map(({size}) => size));
  let rest = tiles.map(tile => ({...tile, area: (tile.size / total) * width * height}));
  let [x, y, w, h] = [0, 0, width, height];
  const placed = [];
  while (rest.length) {
    const side = Math.min(w, h);
    const areas = rest.map(({area}) => area);
    let count = 1;
    while (count < rest.length && worst(areas.slice(0, count + 1), side) <= worst(areas.slice(0, count), side)) count++;
    const thickness = sum(areas.slice(0, count)) / side;
    let offset = 0;
    for (const tile of rest.slice(0, count)) {
      const length = tile.area / thickness;
      placed.push({...tile, ...(w >= h ? {x, y: y + offset, width: thickness, height: length} : {x: x + offset, y, width: length, height: thickness})});
      offset += length;
    }
    if (w >= h) [x, w] = [x + thickness, w - thickness];
    else [y, h] = [y + thickness, h - thickness];
    rest = rest.slice(count);
  }
  return placed;
}

function drawChart() {
  const chart = document.getElementById('chart');
  if (!chart) return;
  const {history} = DATA;
  const start = DATA.periods['1Y'].start;
  const shown = history.dates.map((date, i) => ({date, i})).filter(({date}) => date >= start && date <= F.asOf);
  const ofPortfolio = [
    ['#8fb4ff', shown.map(({i}) => Object.values(history.values).reduce((total, values) => total + values[i], 0))],
    ['#aeb2cc', shown.map(({i}) => history.invested[i])],
  ];
  const {close, scale} = DATA.tickers[state.ticker];
  const lines = state.page === 'portfolio' ? ofPortfolio : [['#8fb4ff', close.slice(-shown.length).map(value => value / scale)]];
  const width = chart.clientWidth, height = 300, left = 56;
  const all = lines.flatMap(([, values]) => values);
  const low = Math.min(...all), high = Math.max(...all);
  const x = i => left + (i / (shown.length - 1)) * (width - left - 4);
  const y = value => 12 + ((high - value) / (high - low)) * (height - 44);
  const grid = [0, 1, 2, 3].map(step => low + ((high - low) * step) / 3).map(
    value => `<line x1="${left}" x2="${width}" y1="${y(value)}" y2="${y(value)}" stroke="#2f3350"/><text x="${left - 8}" y="${y(value) + 4}" text-anchor="end">${number(value, high < 1000 ? 2 : 0)}</text>`,
  );
  const dates = [0.02, 0.35, 0.68].map(part => Math.round(part * shown.length)).map(i => `<text x="${x(i)}" y="${height - 6}">${day(shown[i].date)}</text>`);
  const paths = lines.map(([color, values]) => `<path fill="none" stroke="${color}" stroke-width="2" d="M${values.map((value, i) => `${x(i).toFixed(1)} ${y(value).toFixed(1)}`).join('L')}"/>`);
  chart.innerHTML = `<svg height="${height}" viewBox="0 0 ${width} ${height}" fill="#aeb2cc" font-size="12" aria-hidden="true">${grid.join('')}${dates.join('')}${paths.join('')}</svg>`;
}

// ---- Behaviour ----
const DESIGNS = {a: '../a-toolbar/', b: '../b-header/', c: '../c-page-bar/'};
function reviewBar() {
  if (parameters.has('shot')) return '';
  const query = new URLSearchParams({page: state.page, tab: state.tab, language: state.language});
  const links = Object.entries(DESIGNS).map(
    ([name, folder]) => `<a href="${folder}index.html?${query}" ${name === DESIGN ? 'aria-current="page"' : ''}>${name.toUpperCase()}</a>`,
  );
  const option = (name, label) => `<label><input type="checkbox" data-option="${name}" ${state[name] ? 'checked' : ''}> ${label}</label>`;
  return `<div class="review"><span>Mockup</span>${links.join('')}${option('empty', 'No transactions')}${option('fails', 'Export fails')}
    <a href="#" data-page="${state.page === 'sign-in' ? 'portfolio' : 'sign-in'}">${state.page === 'sign-in' ? 'Signed in' : 'Sign-in page'}</a></div>`;
}

function render() {
  const focused = document.activeElement?.closest('[data-language],[data-menu],[data-export]')?.dataset;
  const scrolled = document.querySelector('main')?.scrollTop ?? 0;
  document.documentElement.lang = state.language;
  document.getElementById('root').innerHTML = frame() + reviewBar();
  drawMap();
  drawChart();
  document.querySelector('main').scrollTop = scrolled;
  if (focused?.language) {
    const choices = `[data-menu="language"], input[data-language="${state.language}"]`;
    document.querySelector(choices)?.focus();
  }
}

function update(changes) {
  Object.assign(state, changes);
  render();
}

function closeMenus(except) {
  document.querySelectorAll('[data-menu]').forEach(button => {
    if (button === except) return;
    button.setAttribute('aria-expanded', 'false');
    document.getElementById(`${button.dataset.menu}-list`).hidden = true;
  });
}

function startExport(format) {
  update({exporting: format, result: null});
  setTimeout(() => update({exporting: null, result: state.fails ? 'error' : 'success'}), 1500);
}

const ACTIONS = {
  copilot: () => update({copilotOpen: !state.copilotOpen}),
  'open-menu': () => update({menuOpen: true}),
  'close-menu': () => update({menuOpen: false}),
  'forget-result': () => update({result: null}),
};

document.addEventListener('click', event => {
  const pressed = event.target.closest('[data-menu],[data-export],[data-page],[data-tab],[data-ticker],[data-do],button[data-language]');
  if (!pressed) {
    if (!event.target.closest('.menu-list')) closeMenus();
    return;
  }
  if (pressed.matches('a')) event.preventDefault();
  const {menu: opened, export: format, page, tab, ticker, language, do: action} = pressed.dataset;
  if (opened) {
    closeMenus(pressed);
    const list = document.getElementById(`${opened}-list`);
    list.hidden = !list.hidden;
    pressed.setAttribute('aria-expanded', String(!list.hidden));
  } else if (format) startExport(format);
  else if (page) update({page, menuOpen: false});
  else if (tab) update({tab});
  else if (ticker) update({ticker, menuOpen: false});
  else if (language) update({language});
  else ACTIONS[action]();
});
document.addEventListener('change', ({target}) => {
  if (target.dataset.option) update({[target.dataset.option]: target.checked, result: null});
  if (target.dataset.language) update({language: target.dataset.language});
});
document.addEventListener('keydown', ({key}) => {
  if (key !== 'Escape') return;
  document.querySelector('[data-menu][aria-expanded="true"]')?.focus();
  closeMenus();
});
let resizing;
addEventListener('resize', () => {
  clearTimeout(resizing);
  resizing = setTimeout(() => [drawMap, drawChart].forEach(draw => draw()), 80);
});
addEventListener('DOMContentLoaded', () => {
  render();
  const opened = parameters.get('open'); // for the screenshots
  if (opened) document.querySelector(`[data-menu="${opened}"]`)?.click();
});
