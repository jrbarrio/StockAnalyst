/** The texts in English. Those with figures or names are functions, so that each language orders and counts in its own
 * way; the figures come already written. In those shown with Rich, `commands` go between backticks and **terms** between
 * asterisks. */
import {day, number, percent, percentage, plain, signedPercent} from '../format';
import type {Criteria, Reasons, Values} from './reasons';

const plural = (count: number, one: string, many: string) => (count === 1 ? one : many);

const DIVIDENDS_COLLECTED = 'Cash dividends earned since your first purchase, gross (before withholding tax)';
const XIRR =
  'Money-weighted return (XIRR): purchases and sales count as money put in and taken out on their dates, so ' +
  'they are not growth; cash dividends count as money received.';
const ON_INVESTED =
  'Gain (value plus cash dividends minus net invested) relative to the net invested (purchases minus sales).';

const oversold = (v: Values) => `elling ${plain(v.sold)} ${v.symbol} on ${v.date} but only ${plain(v.held)} held`;
const found = (values: Values['found']) =>
  values.map(({text, row, sheet}) => `"${text}" in row ${row}${sheet ? ` of ${sheet}` : ''}`).join(' and ');
const utc = (instant: string) => `${instant.slice(11, 16)} UTC on ${day(instant)}`;

/** The names that the exported files have (stockanalyst/adapters/files/names.py), for those that a file lacks. */
export const FILE_COLUMNS: Record<string, string> = {
  date: 'Date',
  ex_date: 'Ex-dividend date',
  ticker: 'Ticker',
  type: 'Type',
  shares: 'Shares',
  price: 'Price',
  currency: 'Currency',
  amount: 'Amount',
  received_as: 'Received as',
};
export const FILE_SHEETS: Record<string, string> = {transactions: 'Transactions', dividends: 'Dividends'};
const namesOf = (names: Record<string, string>, keys: string[]) => keys.map(key => names[key] ?? key).join(', ');

export const en = {
  // --- What several pages use -------------------------------------------------------
  pages: {portfolio: 'My portfolio', tickers: 'My tickers', alerts: 'Alerts', profile: 'My profile'},
  common: {
    cancel: 'Cancel',
    close: 'Close',
    help: 'Help',
    loading: 'Loading…',
    loadingTicker: (symbol: string) => `Loading ${symbol}…`,
    notAvailable: 'Not available.',
    open: 'Open',
    period: 'Period',
    reload: 'Reload',
    show: 'Show',
    stop: 'Stop',
    table: 'Table',
    tryAgain: 'Try again',
  },
  words: {
    amount: 'Amount',
    amountIn: (currency: string) => `Amount (${currency})`,
    date: 'Date',
    dividendYield: 'Dividend yield',
    dividendsCollected: 'Dividends collected',
    exDividendDate: 'Ex-dividend date',
    gain: 'Gain',
    netInvested: 'Net invested',
    perShare: 'Per share',
    price: 'Price',
    pricePerShare: 'Price per share',
    receivedAs: 'Received as',
    shares: 'Shares',
    ticker: 'Ticker',
    type: 'Type',
    value: 'Value',
    volume: 'Volume',
  },
  periods: {
    '1mo': '1M',
    '3mo': '3M',
    '6mo': '6M',
    ytd: 'YTD',
    '1y': '1Y',
    '2y': '2Y',
    '5y': '5Y',
    '10y': '10Y',
    max: 'Max',
  },
  ranges: {'1y': '1Y', '2y': '2Y', '5y': '5Y', '10y': '10Y', '20y': '20Y', max: 'Max'},
  transactionTypes: {buy: 'Buy', company_equity: 'Company equity', scrip: 'Scrip dividend', sell: 'Sell'},
  dividendKinds: {cash: 'Cash', scrip: 'Scrip (shares)'},
  statements: {income_stmt: 'Income statement', balance_sheet: 'Balance sheet', cashflow: 'Cash flow'},
  errors: {
    drawing: 'Something went wrong. Reload the page to try again.',
    unexpected: 'Something went wrong.',
    unreachable: 'The app does not answer. Check that it is running, and try again.',
    nothingToExport: 'There are no transactions to export.',
    anotherAccount: 'Another account has signed in to StockAnalyst in this browser.',
  },

  // --- Around the pages ---------------------------------------------------------------
  /** What the server answers instead of doing something, by its reason. */
  reasons: {
    unknown_type: v => `Unknown transaction type "${v.written}".`,
    only_purchases_are_company_equity: () => 'Only purchases can be company equity.',
    scrip_is_received: () => 'A scrip dividend is shares received, not a sale or a company equity purchase.',
    shares_missing: () => 'Enter how many shares (more than 0).',
    date_in_the_future: () => "The date can't be in the future.",
    date_too_early: v => `The date can't be before ${day(v.date)}.`,
    price_negative: () => "The price can't be negative.",
    number_too_large: v => `Shares and prices can't be more than ${number(v.most, 0)}.`,
    identity_incomplete: () => 'Google gave no email.',
    symbol_missing: () => 'Empty ticker symbol.',
    price_missing: v => `There is no ${v.symbol} price on or before ${v.date}; enter the price you paid.`,
    price_missing_in_file: v => `There is no ${v.symbol} price on or before ${v.date}; write the price you paid.`,
    split_always_counts: () => 'A split that removes shares always counts.',
    unknown_dividend_kind: v => `Unknown dividend type "${v.written}".`,
    not_followed: v => `${v.symbol} is not one of your tickers.`,
    nothing_to_export: () => 'There are no transactions to export.',
    wrong_currency: v => `${v.symbol} is quoted in ${v.currency}, not in "${v.written}".`,
    digits_lost: v => `"${v.written}" has lost digits: write the whole number.`,
    not_a_number: v => `"${v.written}" is not a number.`,
    number_in_two_ways: v =>
      `"${v.written}" can be read in two ways: write ${v.with_decimals} if it has decimals, or ${v.without_decimals} if ` +
      'it does not.',
    number_out_of_range: v => `"${v.written}" is out of range.`,
    not_a_date: v => `"${v.written}" is not a date such as 2021-02-15.`,
    date_in_two_ways: v => `"${v.written}" can be read in two ways: write it as ${v.dates.join(' or ')}.`,
    date_is_a_number: v => `The date is the number ${v.written}: give the cell the format of a date.`,
    date_missing: () => 'The date is missing.',
    type_missing: () => 'The type is missing.',
    not_a_type: v =>
      `"${v.written}" is not a type: use Buy, Company equity, Scrip dividend, Sell, Dividend in cash, Dividend in shares.`,
    received_as_missing: () => 'How the dividend was received is missing.',
    not_received_as: v => `"${v.written}" is not how a dividend is received: use Cash or Shares.`,
    ticker_missing: () => 'The ticker is missing.',
    not_a_ticker: v => `"${v.written}" is not a ticker.`,
    currency_missing: () => 'The currency is missing.',
    amount_without_price: () => 'There is an amount but no price.',
    amount_missing: () => 'The amount is missing: write shares × price.',
    amount_wrong: v =>
      `The amount ${plain(v.amount)} isn't ${plain(v.shares)} shares × ${plain(v.price)}: correct the one that is wrong.`,
    dividend_with_figures: () => 'A dividend in cash or in shares has only a date and a ticker.',
    without_transactions: v => `There are no transactions of ${v.symbol}, in the file or recorded.`,
    opposite_dividend: v => `Row ${v.row}${v.sheet ? ` of ${v.sheet}` : ''} says the opposite of this dividend.`,
    file_too_large: v =>
      `The file is larger than ${v.most} MB. Divide it into several files, and import the oldest rows first.`,
    file_damaged: () =>
      'The file is damaged or of another kind. Save it again as CSV or as Excel (.xlsx), and choose the new one.',
    file_without_rows: () => 'The file has no transactions. Choose another one.',
    file_with_too_many_columns: v =>
      `The file has more than ${number(v.most, 0)} columns. Delete those that you added, and try again.`,
    file_with_too_many_rows: v =>
      `The file has more than ${number(v.most, 0)} transactions. Divide it into several files, and import the oldest ` +
      'rows first.',
    file_with_too_many_tickers: v =>
      `The file has ${v.count} tickers whose data has to be downloaded, and at most ${v.most} can be at once. Divide it ` +
      'into several files, and import the oldest rows first.',
    excel_too_large: () =>
      'The Excel file is too large inside. Divide it into several files, and import the oldest rows first.',
    excel_too_old: () =>
      'This is an old Excel file (.xls), or has a password. Save it as .xlsx without a password, and choose the new one.',
    pdf_not_imported: () => "A PDF can't be imported. Export the portfolio as CSV or Excel, and choose that file.",
    columns_missing: v =>
      `${v.sheet ? `The sheet ${v.sheet}` : 'The file'} lacks these columns: ${namesOf(FILE_COLUMNS, v.columns)}. Only files with ` +
      'the columns of the export can be imported.',
    columns_repeated: v =>
      `${v.sheet ? `The sheet ${v.sheet}` : 'The file'} has more than one column called ${v.columns.join(', ')}. Leave ` +
      'only one.',
    sheet_missing: v =>
      `The file has no sheet called ${namesOf(FILE_SHEETS, [v.sheet!])}. Only Excel files with the sheets of the export can be imported: ` +
      'Transactions and Dividends, even if one is empty.',
    sheets_repeated: v =>
      `The file has more than one sheet with the same data: ${v.sheets.join(', ')}. Leave only one.`,
    numbers_mixed: v =>
      `The file mixes numbers with a decimal comma and with a point: ${found(v.found)}. Write all of them in the same way.`,
    dates_mixed: v =>
      `The file mixes dates with the day first and with the month first: ${found(v.found)}. Write all of them in the ` +
      'same way.',
    not_signed_in: () => 'Sign in to continue.',
    customer_changed: () =>
      'Another account has signed in to StockAnalyst in this browser. Nothing was done; reload the page to continue with ' +
      'that account.',
    wrong_address: v => `Open the app at ${v.detail}.`,
    foreign_request: () => 'Changes are only accepted from the app itself.',
    not_found: () => 'There is nothing at this address.',
    not_accepted: v => `${v.detail}.`,
    wrong_fields: v => `Check these values: ${v.fields.join(', ')}.`,
    ticker_not_found: v => `No data found for "${v.symbol}". Check the symbol on finance.yahoo.com.`,
    ticker_not_loaded: v =>
      `${v.symbol} has not been loaded into the database yet; run: uv run python update_db.py ${v.symbol}.`,
    transaction_not_found: () => 'This transaction is no longer recorded, so nothing was changed.',
    transactions_changed: v =>
      `Nothing was deleted: ${v.symbol} now has ${v.count} recorded transaction${v.count === 1 ? '' : 's'}. Check them ` +
      'and try again.',
    split_not_found: () => 'This split no longer applies to your shares, so nothing was changed.',
    question_changed: () => 'Your transactions have changed, so nothing was done.',
    oversold: v => `S${oversold(v)}.`,
    cannot_delete: v => `Can't delete it: a later sale needs these shares (s${oversold(v)}).`,
    cannot_change_type: v => `Can't change the type: there wouldn't be enough shares (s${oversold(v)}).`,
    cannot_choose_split: v =>
      `Can't change whether the split counts: there wouldn't be enough shares (s${oversold(v)}).`,
    exchange_rate_not_loaded: v =>
      `Your portfolio can't be valued because the exchange rate ${v.symbol} is missing. Load it with ` +
      `\`make load TICKERS="${v.symbol}"\` and reload the page.`,
    import_changed: () => 'Your portfolio has changed since the file was checked, so nothing was imported.',
    files_busy: () => 'The app is busy with other files, so nothing was done with yours. Try again in a moment.',
    changes_busy: () => 'Other changes of yours are still being made, so this one was not. Try again in a moment.',
    yahoo_limit: v =>
      `Yahoo Finance accepts no more requests for now, so ${v.symbol} could not be downloaded. Wait some minutes and try ` +
      'again.',
    yahoo_refused: v =>
      `Yahoo Finance refused to give the data of ${v.symbol}. Try again; if it goes on, the app has to be updated: the ` +
      'details are in its log.',
    yahoo_no_answer: v => `Yahoo Finance gave no useful answer about ${v.symbol}. Try again in a moment.`,
    yahoo_incomplete: v =>
      `Yahoo Finance did not say in which currency ${v.symbol} is quoted, so nothing was stored. Try again in a moment.`,
    copilot_not_configured: () =>
      "The Copilot isn't configured: it needs a valid key of OpenRouter. Put it in `.env` as `OPENROUTER_API_KEY` and " +
      'restart the app.',
    copilot_limit: () => 'The Copilot has reached the limit of requests of its OpenRouter key. Try again later.',
    copilot_limit_until: v =>
      `The Copilot has reached the limit of requests of its OpenRouter key. Try again after ${utc(v.until)}.`,
    copilot_spent: () =>
      'The Copilot has no credit left, or has reached the spending limit of its OpenRouter key. Add credit or raise the ' +
      'limit in OpenRouter.',
    copilot_spent_until: v =>
      'The Copilot has no credit left, or has reached the spending limit of its OpenRouter key. Try again after ' +
      `${utc(v.until)}.`,
    copilot_too_long: () =>
      'This is too long for the AI model or for the limits of its key. Ask for something simpler, or in parts.',
    copilot_too_expensive: () =>
      'This costs more than the credit in OpenRouter allows for one request. Ask for something simpler, or in parts, or ' +
      'add credit in OpenRouter.',
    copilot_model: () =>
      "The AI model can't be used. Check `OPENROUTER_MODEL` in `.env`: the model has to exist and support tools. Then " +
      'restart the app.',
    copilot_not_allowed: () =>
      "The OpenRouter key isn't allowed to do this: it lacks a permission, or one of its guardrails blocked the question. " +
      'Check the key in OpenRouter, or ask in another way.',
    copilot_refused: () => 'The AI model, or OpenRouter, refused this question. Ask it in another way.',
    copilot_no_provider: () =>
      'No provider can answer with the AI model now. Try again in a moment. If it goes on, check `OPENROUTER_MODEL` in ' +
      '`.env`: the model has to support tools.',
    copilot_unavailable: () => 'The AI models are busy or gave no useful answer. Try again in a moment.',
    storage_unavailable: v => `Could not connect to the database. Start it with \`make db-up\`.\n\n${v.detail}`,
    internal: () => 'Something went wrong. The details are in the log of the app.',
  } satisfies Reasons,
  layout: {
    navigation: 'Pages',
    openMenu: 'Open menu',
    closeMenu: 'Close menu',
    signedInAs: (name: string) => `Signed in as ${name}`,
    logOut: 'Log out',
    account: 'Account',
    accountOf: (name: string) => `Account: ${name}`,
    stillSignedIn: 'You are still signed in.',
    languageNotChanged: 'The language was not changed.',
  },
  language: 'Language',
  signIn: {
    introduction: 'Sign in to keep your own list of stocks and browse their prices, financials, dividends and news.',
    where: 'The button to sign in is at the top right of the page.',
    withGoogle: 'Sign in with Google',
    withAnother: 'Sign in with another account',
    notConfigured:
      'Google sign-in is not configured yet. Fill in the client id and secret, and the cookie secret, in ' +
      '`secrets.toml` (see `secrets.toml.example`) and restart the app.',
    rejected: {
      no_email: "Your Google account didn't share an email address, which StockAnalyst needs. Try another account.",
      no_database:
        'Could not connect to the database. Start it with `make db-up` and sign in again. The reason is in the ' +
        'log of the app.',
      failed: "The sign-in with Google didn't finish. Try again.",
    },
  },
  profile: {
    name: 'Name',
    email: 'Email',
    memberSince: 'Member since',
    signedIn: 'Signed in',
    fromGoogle: 'Signed in with your Google account. Your name and email come from Google.',
  },

  // --- Dividend value criteria --------------------------------------------------------
  verdicts: {
    all_met: 'All criteria met',
    timing_pending: 'Fundamentals met, timing signals pending',
    not_met: 'Fundamentals not met',
  },
  /** Of the criteria: their names and what was compared, or why it can't be told. */
  criteria: {
    yield: {
      name: () => 'Yield above its 5-year average',
      detail: v => `Yield ${percentage(v.yield_pct)} against a 5-year average of ${percentage(v.average_yield_pct)}`,
      unknown: 'Yield or 5-year average not available',
    },
    payout: {
      name: v => `Payout ratio under ${percent(v.most, 0)}`,
      detail: v => `Payout ratio ${percent(v.payout_ratio, 0)}`,
      unknown: 'Payout ratio not available',
    },
    dividends: {
      name: () => 'Dividends every year for 5 years, no cuts',
      detail: v =>
        v.years_without.length
          ? `No dividends in ${v.years_without.join(', ')}`
          : v.years_with_a_cut.length
            ? `Dividend cut in ${v.years_with_a_cut.join(', ')}`
            : `Paid every year ${v.first_year}–${v.last_year} without cuts`,
      unknown: '',
    },
    pe: {
      name: v => `P/E under ${v.most}`,
      detail: v => `Trailing P/E ${number(v.trailing_pe, 1)}`,
      unknown: 'P/E not available (no earnings or no data)',
    },
    rsi: {
      name: () => 'RSI recovering from oversold',
      detail: v => `RSI ${number(v.rsi, 1)}, lowest ${number(v.lowest_rsi, 1)} in the last ${v.days} trading days`,
      unknown: 'Not enough price history',
    },
    bollinger: {
      name: () => 'Price near or below the lower Bollinger band',
      detail: v => `Price ${number(v.price)}, bands ${number(v.lower_band)} – ${number(v.upper_band)}`,
      unknown: 'Not enough price history',
    },
    sma200: {
      name: () => 'Pullback toward a rising SMA 200',
      detail: v =>
        `SMA 200 ${number(v.sma200)}, ${v.rising ? 'rising' : 'falling'} over ${v.days} days; ` +
        `price ${signedPercent(v.from_sma200, 1)} from it`,
      unknown: 'Not enough price history',
    },
    ema: {
      name: () => 'EMA 12 above EMA 26 (rebound confirmed)',
      detail: v =>
        (v.above ? 'Above' : 'Below') +
        (v.crossed_days_ago === null ? '' : ` since they crossed ${v.crossed_days_ago} trading days ago`),
      unknown: 'Not enough price history',
    },
  } satisfies Criteria,
  screen: {
    title: 'Dividend value criteria:',
    counts: (fundamentals: string, timing: string) => `(${fundamentals} fundamentals, ${timing} timing signals)`,
    fundamentals: 'Fundamentals (all needed)',
    timing: (least: number) => `Timing (at least ${least})`,
    notAdvice:
      'A mechanical check of your criteria for undervalued stocks with continuous dividends, not investment advice.',
  },
  alerts: {
    introduction:
      'Your tickers, owned and under observation, placed by the entry criteria they meet: the best matches are at the ' +
      'top right. A mechanical check of your criteria, not investment advice.',
    checking: 'Checking your tickers…',
    none: 'No tickers to check yet. Add some to your observation list in My tickers.',
    allMet: 'All criteria met',
    entrySignal: 'Entry signal',
    entrySignalHelp: (least: number) => `At least ${least} timing signals met, whatever the fundamentals`,
    checked: 'Tickers checked',
    fundamentalsMet: 'Fundamentals met',
    timingMet: 'Timing signals met',
    tickerInGrid: (symbol: string, name: string, timing: number, fundamentals: number, entry: boolean) =>
      `${symbol}: ${name}, ${timing} timing signals and ${fundamentals} fundamentals met${entry ? ', entry signal' : ''}`,
    ranking: 'Ranking',
    owned: 'owned',
    selected: 'selected',
    counts: (timing: string, fundamentals: string) => `${timing} timing, ${fundamentals} fundamentals`,
    order: (least: number) =>
      'All criteria met first, then by timing signals, then by fundamentals. Framed tickers have an entry signal: at ' +
      `least ${least} timing signals, whatever the fundamentals.`,
  },

  // --- Tickers ------------------------------------------------------------------------
  tickers: {
    welcome: 'Welcome to StockAnalyst',
    none:
      'You are not following any tickers yet. Add one to watch in the sidebar, or record the stocks you own in the ' +
      'Transactions tab of My portfolio.',
    owned: (count: number) => `My tickers (${count})`,
    noneOwned: 'No stocks owned yet.',
    record: 'Record purchases and sales',
    observation: (count: number) => `Observation (${count})`,
    stopFollowing: (symbol: string) => `Stop following ${symbol}`,
    alsoDelete: (symbol: string, count: number) =>
      `Stop following ${symbol} and delete its ${count} ${plural(count, 'transaction', 'transactions')}? ` +
      "This can't be undone.",
    delete: (symbol: string) => `Delete ${symbol}`,
    add: 'Add a ticker',
    addHelp: 'Madrid-listed stocks end in .MC, e.g. TEF.MC. Crypto looks like BTC-EUR.',
    addExample: 'Any Yahoo Finance symbol, e.g. AAPL',
    addToObservation: 'Add to observation',
    notFound: (symbol: string) => `No data found for "${symbol}".`,
    source: 'Data from Yahoo Finance via yfinance, stored in Postgres. Refresh it with `make load`.',
    loadedAt: (symbol: string, when: string) => `${symbol} data loaded: ${when}`,
    latestPrice: (symbol: string, day: string) => `${symbol} latest price: ${day}`,
    pricesAsOf: (day: string) => `Prices as of ${day}`,
    tabs: {
      chart: 'Chart',
      technical: 'Technical',
      profile: 'Profile',
      financials: 'Financials',
      dividends: 'Dividends',
      analysts: 'Analysts',
      holders: 'Holders',
      news: 'News',
    },
    noNews: 'No recent news.',
  },
  charts: {millions: 'Millions'},
  figures: {
    yearLow: '52-week low',
    yearHigh: '52-week high',
    averageVolume: 'Avg volume',
    marketCap: 'Market cap',
    trailingPe: 'P/E (trailing)',
    forwardPe: 'P/E (forward)',
    trailingEps: 'EPS (trailing)',
    priceToBook: 'Price / book',
    beta: 'Beta',
  },
  glance: {
    title: 'At a glance',
    timing: 'Timing signals',
    fundamentals: 'Fundamentals',
    met: (met: number, all: number) => `${met} of ${all}`,
    target: '12-month technical target',
    youHold: 'You hold',
    noShares: 'No shares',
    shares: (shares: string) => `${shares} shares`,
    notAdvice: 'A mechanical check of your criteria and a reading of past prices, not investment advice.',
  },
  prices: {
    chart: 'Chart',
    styles: {candles: 'Candles', line: 'Line'},
    averages: 'Moving averages',
    none: 'No price history returned for this period.',
    return: 'Return over period',
    lastClose: 'Last close',
    table: 'Price table',
    open: 'Open',
    high: 'High',
    low: 'Low',
    close: 'Close',
    adjustedClose: 'Adj Close',
  },
  technical: {
    keyRisk: 'Key risk:',
    catalyst: 'Catalyst:',
    asOf: (day: string) =>
      `Indicators on daily closes up to ${day}, computed with TA-Lib. A reading of past prices, not investment advice.`,
    none: 'No price history to analyse.',
    trend: 'Trend',
    trends: {bullish: 'Bullish', bearish: 'Bearish', mixed: 'Mixed'},
    rsiZones: {overbought: 'Overbought', oversold: 'Oversold', neutral: 'Neutral'},
    adxStrengths: {strong: 'Strong trend', developing: 'Developing trend', weak: 'Weak trend'},
    bandPositions: {
      above: 'Above the upper band',
      upper_region: 'Upper band region',
      middle_region: 'Middle band region',
      lower_region: 'Lower band region',
      below: 'Below the lower band',
    },
    unknownBands: 'Not available',
    summary: {
      averages: (price: string, sma50: string, sma200: string) =>
        `${price} against SMA 50 ${sma50} and SMA 200 ${sma200}`,
      trend: {
        bullish: (price: string) => `The trend is bullish: the price (${price}) is above both moving averages.`,
        bearish: (price: string) => `The trend is bearish: the price (${price}) is below its moving averages.`,
        mixed: (price: string) => `The trend is mixed: the price (${price}) is between its moving averages.`,
      },
      adx: {
        strong: (adx: string) => `ADX ${adx} points to a strong trend, so the current direction is well established.`,
        developing: (adx: string) => `ADX ${adx} points to a developing trend.`,
        weak: (adx: string) => `ADX ${adx} points to a weak trend.`,
      },
      rsi: {
        overbought: (rsi: string) => `RSI ${rsi} is overbought: the rise may be stretched and a pause is common.`,
        oversold: (rsi: string) => `RSI ${rsi} is oversold: selling may be exhausted and a rebound is common.`,
        neutral: (rsi: string) => `RSI ${rsi} is neutral.`,
      },
      momentum: (positive: boolean, days: number | null) =>
        `Short-term momentum is ${positive ? 'positive' : 'negative'}: EMA 12 ` +
        (days === null
          ? `is ${positive ? 'above' : 'below'} EMA 26.`
          : `has been ${positive ? 'above' : 'below'} EMA 26 since they crossed ${days} trading days ago.`),
      bands: {
        above: 'The price is above the upper band of the Bollinger Bands.',
        upper_region: 'The price is in the upper band region of the Bollinger Bands.',
        middle_region: 'The price is in the middle band region of the Bollinger Bands.',
        lower_region: 'The price is in the lower band region of the Bollinger Bands.',
        below: 'The price is below the lower band of the Bollinger Bands.',
      },
      risk: (gain: string, volatility: string, drawdown: string) =>
        `Over the last year it returned ${gain} with ${volatility} annualized volatility and a maximum drawdown of ` +
        `${drawdown}.`,
    },
    risks: {
      death_cross: (days: number) =>
        `Death cross ${days} trading days ago (SMA 50 below SMA 200): the long-term trend has turned down.`,
      below_averages: () => 'The price is below its moving averages; the downtrend has not reversed yet.',
      overbought: () => 'RSI is overbought: a pullback toward the moving averages is possible.',
      without_direction: () => 'ADX is weak: the price lacks a clear direction and signals are less reliable.',
    },
    catalysts: {
      golden_cross_ahead: () =>
        'SMA 50 climbing back above SMA 200 (a golden cross) would signal the long-term trend turning up.',
      above_sma50: (sma50: string) => `A close above SMA 50 (${sma50}) would be the first sign of the trend improving.`,
      golden_cross: (_: string, days: number) =>
        `Golden cross ${days} trading days ago supports the uptrend while the price holds above SMA 50.`,
    },
    trendHelp: (price: string, sma50: string, sma200: string) =>
      `Price ${price} against SMA 50 ${sma50} and SMA 200 ${sma200}. Bullish: above both; ` +
      'bearish: below them; mixed: in between.',
    rsiHelp: 'Relative Strength Index: above 70 overbought, below 30 oversold.',
    adxHelp:
      'Average Directional Index, the strength of the trend whatever its direction: 25 or more is a strong trend, ' +
      'under 20 a weak one.',
    crossed: (days: number) => `Crossed ${days} trading days ago`,
    emaHelp: 'Short-term momentum: bullish while the 12-day EMA is above the 26-day EMA.',
    bandsHelp: (lower: string, upper: string, middle: string) => `Bands ${lower} – ${upper}, middle ${middle}.`,
    target: 'Technical target (12M)',
    targetHelp: (low: string, high: string) =>
      `1-year range ${low} – ${high}. Bullish trend: the 1-year high; otherwise the 50% ` +
      'Fibonacci retracement of that range.',
    risk: 'Risk (last 12 months)',
    return: 'Return',
    volatility: 'Volatility',
    volatilityHelp: 'Annualized standard deviation of daily returns',
    sharpe: 'Sharpe ratio',
    sharpeHelp: 'Return / volatility (risk-free rate 0)',
    sortino: 'Sortino ratio',
    sortinoHelp: 'Return / annualized volatility of the down days only',
    maxDrawdown: 'Max drawdown',
    maxDrawdownHelp: 'Largest fall from a previous high',
    averageDrawdown: 'Avg drawdown',
    days: (days: string) => `${days} days`,
    averageDrawdownHelp: 'Average length of the periods below a previous high, in trading days',
    upperBand: 'Bollinger upper',
    lowerBand: 'Bollinger lower',
  },
  company: {
    summary: 'Business summary',
    noSummary: 'No summary available.',
    title: 'Company',
    sector: 'Sector',
    industry: 'Industry',
    country: 'Country',
    city: 'City',
    employees: 'Employees',
    statistics: 'Key statistics',
    valuation: 'Valuation',
    enterpriseValue: 'Enterprise value',
    evToEbitda: 'EV / EBITDA',
    evToRevenue: 'EV / revenue',
    priceToSales: 'Price / sales',
    peg: 'PEG ratio',
    profitability: 'Profitability',
    profitMargin: 'Profit margin',
    operatingMargin: 'Operating margin',
    returnOnAssets: 'Return on assets',
    returnOnEquity: 'Return on equity',
    revenueGrowth: 'Revenue growth',
    balance: 'Balance sheet',
    totalCash: 'Total cash',
    totalDebt: 'Total debt',
    debtToEquity: 'Debt / equity',
    currentRatio: 'Current ratio',
    freeCashFlow: 'Free cash flow',
  },
  financials: {
    statement: 'Statement',
    frequency: 'Frequency',
    frequencies: {annual: 'Annual', quarterly: 'Quarterly'},
    none: 'No data returned for this statement.',
  },
  tickerDividends: {
    none: 'No dividend history.',
    splits: 'Splits',
    ratio: 'Ratio',
    noSplits: 'No splits recorded.',
    last: 'Last dividend',
    annualRate: 'Annual rate',
    averageYield: '5y avg yield',
    payout: 'Payout ratio',
    all: 'All dividend payments',
    dividend: 'Dividend',
    range: 'Range',
    noneIn: (years: number) => `No dividends in the last ${years} ${plural(years, 'year', 'years')}.`,
    payments: (range: string) => `Dividends per share, each payment by ex-dividend date (last ${range})`,
    perYear: 'Dividends per share by year (grey = current year so far)',
    next: 'Next dividend',
    nextEstimated: 'Next dividend (estimated)',
    nextExDate: 'Next ex-dividend date',
    nextExDateHelp: (note: string) => `${note} Buy before this date to earn the dividend.`,
    paymentDate: 'Payment date',
    notAnnounced: 'Not announced yet.',
    noneExpected: 'None expected: no dividend announced and none paid in the last 12 months.',
    estimated: "Estimated: last year's dividend on the same date a year later, not announced yet.",
    announced: 'Announced by the company (Yahoo Finance).',
  },
  analysts: {
    consensus: 'Consensus',
    count: 'Analysts',
    mean: 'Target (mean)',
    low: 'Target (low)',
    high: 'Target (high)',
    againstPrice: (change: string) => `${change} vs price`,
    none: 'No analyst recommendations returned.',
    recommendations: 'Analyst recommendations',
    ratings: {strong_buy: 'Strong buy', buy: 'Buy', hold: 'Hold', sell: 'Sell', strong_sell: 'Strong sell'},
    month: (monthsAgo: number) =>
      monthsAgo ? `${monthsAgo} ${plural(monthsAgo, 'month', 'months')} ago` : 'This month',
  },
  holders: {
    major: 'Major holders',
    breakdown: 'Breakdown',
    institutional: 'Top institutional holders',
    holder: 'Holder',
    reported: 'Date reported',
    held: '% held',
    change: '% change',
  },

  // --- Portfolio ----------------------------------------------------------------------
  portfolio: {
    tabs: {value: 'Value', transactions: 'Transactions', dividends: 'Dividends'},
    asOf: (day: string) => `Values as of ${day}, the latest date with prices for all your stocks`,
    waitingFor: (symbols: string) => `(newer prices are waiting for ${symbols})`,
    empty: 'Your portfolio is empty. Record the stocks you have bought in the Transactions tab.',
    noShares: 'You hold no shares right now; the chart shows your earlier holdings.',
    about: (currency: string) =>
      `Values in ${currency}; holdings in other currencies are converted at each day's exchange rate. The value uses the ` +
      'shares you held on each day, from your purchases and sales. "Net invested" is what you paid for purchases minus ' +
      'what you received from sales. The gains include the cash dividends collected.',
    dayChange: 'Day change',
    dayChangeOf: (day: string) => `Day change (${day})`,
    dayChangeHelp: 'Change on the valuation date against the previous trading day',
    gainIn: (period: string) => `Gain (${period})`,
    gainInHelp: 'Change in value plus dividends collected, not counting purchases and sales in the period',
    dividendsIn: (period: string) => `Dividends (${period})`,
    dividendsInHelp: 'Cash dividends collected in the selected period',
    totalGain: 'Total gain',
    totalGainHelp: (scrip: string, purchased: string, dividends: string, sold: string | null) =>
      `Current value of your scrip shares (${scrip}) plus current value minus purchase value of ` +
      `your purchased shares (${purchased}) plus cash dividends collected ` +
      `(${dividends})${sold ? ` plus gains on shares sold (${sold})` : ''}, since your first purchase.`,
    netInvestedHelp: 'Purchases minus sales',
    dividendsCollectedHelp: `${DIVIDENDS_COLLECTED}. Scrip dividends count as shares instead.`,
    dividendYieldHelp: (lastYear: string) => `Cash dividends of the last 12 months (${lastYear}) relative to the value`,
    tooYoung: 'The portfolio is less than 12 months old.',
    growth: 'Growth (last 12 months)',
    growthHelp: (from: string, to: string) => `${XIRR} From the value on ${from} to ${to}.`,
    annualizedGrowth: 'Annualized growth',
    annualizedGrowthHelp: (since: string, underAYear: boolean) =>
      `${XIRR} Per year since your first purchase on ${since}.` +
      (underAYear ? ' That is less than a year ago, so the annualized rate can look extreme.' : ''),
    onInvested: 'Gain on invested (last 12 months)',
    onInvestedHelp:
      `${ON_INVESTED} The gain of the last 12 months divided by the net invested a year ago; money added during the ` +
      'year is not in the base.',
    annualizedOnInvested: 'Annualized gain on invested',
    annualizedOnInvestedHelp: (since: string) =>
      `${ON_INVESTED} The total gain spread evenly over the years since your first purchase on ${since}, as ` +
      'if all the money had been invested that day.',
  },
  map: {
    colourBy: 'Colour by',
    colours: {day: 'Day', period: 'Period', gain: 'Gain'},
    help: (period: string) => `The Day, ${period} and Gain columns of the table below`,
    open: (summary: string) => `Open ${summary}`,
  },
  valueChart: {
    views: {total: 'Total value', stock: 'By stock', gain: 'Gain'},
    about: {
      total:
        'the combined value of your stocks each day, that value plus the dividends collected so far, the money you ' +
        'have put in, and the dividends collected',
      stock: 'the same value split by stock',
      gain: 'value plus dividends collected minus net invested: what you have earned so far',
    },
    none: 'No price history for this period.',
    short: (since: string) =>
      `Your portfolio starts on ${since} (your first recorded purchase), so there is almost no history to plot ` +
      'yet. If you bought earlier, record your real purchase dates and prices in the Transactions tab.',
    withDividends: 'Value + dividends',
    ofStocks: 'Value of your stocks',
    total: 'Total',
    titles: {
      total: (currency: string) => `Value of your stocks (${currency})`,
      stock: (currency: string) => `Value by stock (${currency})`,
      gain: (currency: string) => `Gain: value + dividends - net invested (${currency})`,
    },
  },
  holdings: {
    averageCost: 'Avg cost',
    cost: (currency: string) => `Purchase value (${currency})`,
    value: (currency: string) => `Value (${currency})`,
    weight: 'Weight',
    dividends: (currency: string) => `Cash dividends (${currency})`,
    scripShares: 'Scrip shares',
    day: 'Day',
  },
  dividends: {
    none: 'No dividends yet. Record the stocks you have bought in the Transactions tab.',
    about:
      'Dividends are gross (before withholding tax), earned on the shares held the day before each ex-dividend ' +
      'date. Only cash dividends count as dividends collected. Scrip dividends count as the shares you received: ' +
      'those shares cost nothing, so they are not money invested and lower your average cost.',
    collectedHelp: DIVIDENDS_COLLECTED,
    lastYear: 'Last 12 months',
    lastYearHelp: 'Cash dividends collected in the last 12 months',
    yieldHelp: 'Cash dividends of the last 12 months relative to the current value',
    asShares: 'Received as shares',
    asSharesHelp: 'Worth of the scrip dividends, received as new shares. Not counted as dividends collected.',
    views: {stock: 'By stock', total: 'Total'},
    captions: {
      stock:
        'All dividends received: cash (plain bars) and scrip shares (hatched /). Only the cash ones count as dividends ' +
        'collected in the figures and the value chart.',
      total:
        'Yearly totals of all dividends received: cash and scrip shares. Only the cash ones count as dividends ' +
        'collected in the figures and the value chart.',
    },
    perYear: (currency: string) => `Dividends received per year (${currency})`,
    totalPerYear: (currency: string) => `Total dividends received per year (${currency})`,
    inChart: {cash: 'cash', scrip: 'scrip', total: 'total'},
    legend: {cash: 'Cash', scrip: 'Scrip'},
    history: 'Dividend history',
    allTickers: 'All tickers',
    receivedAsHelp: 'In cash, or as new shares instead of cash (scrip dividend)',
    perShareHelp: "In the ticker's currency",
    receivedAs: (symbol: string, date: string) => `${symbol} dividend of ${date} received as`,
    recorded:
      'Scrip dividends recorded as transactions stay scrip: to receive them in cash, delete the Scrip dividend ' +
      'transaction in Transactions, or change its type.',
    totals: (payments: number, cash: string, scrip: string, suggested: number) =>
      `${payments} payments: ${cash} collected in cash; ${scrip} ` +
      'taken as scrip shares. Cash dividends count as dividends collected; scrip dividends count as the shares ' +
      `you received. ${suggested} of the scrip ones are suggested because a small purchase of the same stock ` +
      '(worth about the dividend) was recorded around the ex-dividend date; check them. You can change how any payment was ' +
      'received, except those recorded as a Scrip dividend transaction.',
  },
  futureDividends: {
    title: 'Future dividends',
    groupBy: 'Group by',
    groups: {month: 'Month', year: 'Year'},
    none: 'None of your current holdings paid dividends in the last 12 months.',
    expectedTo: (month: string) => `Expected to ${month}`,
    expectedToHelp: (year: string) => `From today to the end of ${year}, the last projected year`,
    nextYear: 'Next 12 months',
    forwardYield: 'Forward yield',
    forwardYieldHelp: 'Next 12 months of expected dividends relative to the current value',
    next: 'Next payment',
    nextHelp: (symbol: string, day: string) => `${symbol}, ex-dividend around ${day}`,
    payments: (count: number) => `Expected payments (${count})`,
    approximateDate: 'Ex-dividend date (approx.)',
    chart: {
      month: (currency: string) => `Expected dividends per month (${currency})`,
      year: (currency: string) => `Expected dividends per year (${currency})`,
    },
    about:
      'Projection from today to December of next year: each company repeats the dividends per share it paid over the ' +
      "last 12 months, on the same dates, on the shares you hold today and at today's exchange rates. Gross amounts, " +
      'whether they end up paid in cash or as scrip shares. Dividend changes, special dividends and new purchases are ' +
      'not foreseen.',
  },

  // --- Transactions -------------------------------------------------------------------
  form: {
    introduction:
      'Record your purchases and sales; your holdings, average cost, gains and dividends are calculated from them.',
    tickerHelp: 'Any Yahoo Finance symbol. Madrid-listed stocks end in .MC, e.g. TEF.MC. Crypto looks like BTC-EUR.',
    tickerExample: 'e.g. TEF.MC',
    typeHelp:
      'Company equity: shares bought through a company equity plan (e.g. an employee stock purchase ' +
      'plan). Scrip dividend: new shares received instead of a cash dividend; they cost nothing.',
    sharesExample: 'e.g. 100',
    priceHelp:
      "In the ticker's currency. Leave empty to use that day's closing price. For a scrip " +
      'dividend, what each share received was worth.',
    daysClose: "Day's close",
    record: 'Record',
    checkValues: (names: string) => `Check these values: ${names}.`,
    twoWays: (field: string, written: string, withDecimals: string, without: string) =>
      `${field}: "${written}" can be read in two ways: write ${withDecimals} or ${without}.`,
    enterTicker: 'Enter a ticker.',
    enterDate: 'Enter the date.',
    recorded: {
      buy: (shares: string, symbol: string, date: string, price: string) =>
        `Bought ${shares} ${symbol} on ${date} at ${price}.`,
      company_equity: (shares: string, symbol: string, date: string, price: string) =>
        `Bought (company equity) ${shares} ${symbol} on ${date} at ${price}.`,
      sell: (shares: string, symbol: string, date: string, price: string) =>
        `Sold ${shares} ${symbol} on ${date} at ${price}.`,
      scrip: (shares: string, symbol: string, date: string, price: string) =>
        `Received ${shares} ${symbol} as a scrip dividend on ${date}, worth ${price} each.`,
    },
  },
  history: {
    title: (count: number) => `Transaction history (${count})`,
    none: 'No transactions yet.',
    delete: 'Delete',
    changeType: 'Change type',
    typeOf: (transaction: string) => `Type of ${transaction}`,
    changeTo: (type: string) => `Recorded as ${type}. Change to:`,
    changed: (shares: string, symbol: string, date: string, type: string) =>
      `Changed ${shares} ${symbol} of ${date} to ${type}.`,
    markedAsCash: (date: string) => `Its dividend of ${date} is now marked as Cash.`,
    recognized: (date: string) =>
      `It is shown as Scrip because it counts as the shares of the dividend of ${date}. If you received that one in ` +
      'cash, choose Cash for it in the Dividend history.',
    types: {buy: 'Buy', sell: 'Sell', company_equity: 'Company equity', scrip: 'Scrip', split: 'Split'},
    companyEquityHelp: 'Shares bought through a company equity plan',
    scripHelp: 'Shares received as a scrip dividend',
    recognizedHelp:
      'Recorded as Buy, but it counts as the shares of a scrip dividend: it is the purchase worth closest to a dividend ' +
      'that is marked as scrip in the Dividend history. If you received that dividend in cash, choose Cash for it there.',
    notCounted: ', not counted',
    leftOutHelp: (ratio: string, shares: string) =>
      `Stock split ${ratio}. You chose not to count it: it would add ${shares} shares`,
    addedHelp: (ratio: string) => `Stock split ${ratio}: shares added at no cost`,
    removedHelp: (ratio: string) => `Stock split ${ratio}: shares removed at no cost`,
    count: 'Count',
    dontCount: "Don't count",
    countSplit: (symbol: string, date: string) => `Count the split of ${symbol}, ${date}`,
    dontCountSplit: (symbol: string, date: string) => `Don't count the split of ${symbol}, ${date}`,
    about:
      "Prices and amounts are in each ticker's currency, as recorded. **Scrip**: shares received as a " +
      'scrip dividend, recorded with the Scrip dividend type, or the purchase of the same stock worth closest to a ' +
      'dividend, around its ex-dividend date, if that dividend is marked as scrip in the Dividend history of My ' +
      'portfolio (change it there to Cash to make it a normal purchase). They count as free shares: their amount is not ' +
      'money invested and adds no cost. Change type corrects how a transaction was recorded, with the price it has; to ' +
      'correct anything else, delete it and record it again. **Company equity**: shares bought through a ' +
      'company equity plan; they count as a normal purchase at the price recorded. **Split**: shares a ' +
      'stock split added to (or a reverse split removed from) the shares you held the day before, rounded down to whole ' +
      "shares; they come from the split itself, cost nothing and can't be deleted. Don't count leaves out those of a " +
      "split, if you recorded the same shares yourself or didn't receive them.",
  },
  splits: {
    label: (symbol: string, date: string) => `Split of ${symbol}, ${date}`,
    title: 'Are these the same shares?',
    question: {
      buy: (symbol: string, date: string, added: string, recorded: string, recordedOn: string) =>
        `The split of ${symbol} on ${date} already added ${added} shares, and you recorded a purchase of ` +
        `${recorded} on ${recordedOn}. If they are the same, they count twice.`,
      scrip: (symbol: string, date: string, added: string, recorded: string, recordedOn: string) =>
        `The split of ${symbol} on ${date} already added ${added} shares, and you recorded a scrip dividend of ` +
        `${recorded} on ${recordedOn}. If they are the same, they count twice.`,
    },
    same: "Same shares: don't count the split",
    different: 'Different: count both',
    more: (count: number) => `And ${count} more ${plural(count, 'question like this', 'questions like these')}.`,
    bothCount: (symbol: string, date: string) =>
      `The split of ${symbol} on ${date} and the shares that you recorded both count, as before.`,
    countsAgain: (symbol: string, date: string, shares: string) =>
      `The split of ${symbol} on ${date} counts again: it adds ${shares} shares.`,
    noLonger: (symbol: string, date: string, shares: string) =>
      `The split of ${symbol} on ${date} no longer counts: ${shares} shares fewer.`,
    atPrice: (date: string) =>
      `Those that you recorded on ${date} count at the price you recorded. If they were free, change their type to ` +
      'Scrip dividend.',
  },
  exporting: {
    title: 'Export',
    unprotected: "The files have your financial data and aren't protected: keep them somewhere safe.",
    formats: {
      csv: 'Transactions and marked dividends',
      xlsx: 'Overview, holdings and transactions',
      pdf: "A report to read. It can't be imported",
    },
    nothing: 'There is nothing to export yet.',
    busy: 'Preparing…',
    preparing: (format: string) => `Preparing the ${format} file…`,
    notDownloaded: (format: string) => `The ${format} file was not downloaded.`,
  },
  importing: {
    button: 'Import',
    title: 'Import transactions',
    introduction:
      'Choose a CSV or Excel (.xlsx) file, such as those that Export gives. Its transactions and marked dividends ' +
      'are added to yours: nothing is changed or deleted, and you see what will be added before anything is ' +
      'recorded.',
    limits: "Up to 5 MB, 5,000 rows and 50 tickers that aren't in the app yet.",
    choose: 'Choose a file',
    chooseAnother: 'Choose another file',
    checkAgain: 'Check it again',
    checking: 'Checking the file…',
    downloading: (number: number, total: number, symbol: string) => `Downloading ${number} of ${total}: ${symbol}…`,
    file: 'File:',
    /** What would be added, or was; one of them can be 0. */
    things: (transactions: number, choices: number, written: (count: number) => string) =>
      [
        transactions && `${written(transactions)} ${plural(transactions, 'transaction', 'transactions')}`,
        choices && `${written(choices)} ${plural(choices, 'choice', 'choices')}`,
      ]
        .filter(Boolean)
        .join(' and '),
    added: (things: string) => `Added ${things}.`,
    adding: (things: string) => `Adding ${things}…`,
    add: (things: string) => `Add ${things}`,
    changed:
      'Your portfolio has changed since the file was checked, so nothing was imported. This is what it would do now.',
    uncertain:
      'It is not known whether the file was imported. Check it again: what was recorded will appear as already recorded.',
    tooLarge: 'The file is larger than 5 MB. Divide it into several files, and import the oldest rows first.',
    unreadable: "The file couldn't be read. Choose it again.",
    nothingUntilCorrected:
      'Nothing can be imported until this is corrected. Correct it in the file, save it and choose it again.',
    wrong: 'What is wrong',
    where: 'Where',
    problem: 'Problem',
    row: 'Row',
    rowAt: (row: string) => `Row ${row}`,
    rowsAt: (rows: string) => `Rows ${rows}`,
    rowInSheet: (sheet: string, row: number) => `${sheet}, row ${row}`,
    someRows: (rows: string, more: number) => `${rows} and ${more} more`,
    unknownTicker: (symbol: string) => `Yahoo Finance has no data for "${symbol}". Correct the ticker.`,
    later: (count: number) =>
      `The file also has ${count} ${plural(count, 'ticker', 'tickers')} whose data will be downloaded once this is right.`,
    nothingToAdd: 'Everything in the file is already recorded: there is nothing to add.',
    nothingToAddKept: 'There is nothing to add: everything in the file is already recorded, or marked the other way.',
    unusedColumns: (columns: string) => `These columns are not used: ${columns}.`,
    missingRates: (rates: string) =>
      "An exchange rate could not be downloaded. After importing, your portfolio can't be valued until it is loaded " +
      `with \`make load TICKERS="${rates}"\`.`,
    farPrices: (rows: string, count: number) =>
      `Check the price in ${plural(count, 'row', 'rows')} ${rows}: it is very far from that day's close. A spreadsheet ` +
      'may have taken a decimal comma for one of thousands.',
    retyped: (rows: string, count: number) =>
      `Check ${plural(count, 'row', 'rows')} ${rows}: already recorded with another type, perhaps because you changed it ` +
      `after exporting the file. If you confirm, ${plural(count, 'it is', 'they are')} added as well.`,
    likeSplit: (rows: string, count: number) =>
      `Check ${plural(count, 'row', 'rows')} ${rows}: ${plural(count, 'it looks', 'they look')} like shares that a split ` +
      'already adds, and would count twice. After importing, the page asks whether they are the same.',
    toAdd: 'To add',
    choicesToAdd: 'Dividend choices to add',
    choicesKept: 'Dividend choices recorded the other way, which stay as they are',
    skipped: 'Already recorded, and skipped',
    choicesSkipped: 'Dividend choices already recorded, and skipped',
    recordedAs: (type: string) => `(already recorded as ${type})`,
    likeSplitOf: (date: string) => `(like the split of ${date})`,
    daysClose: "(day's close)",
    closedAt: (price: string) => `(that day it closed at ${price})`,
    noDividend: '(there is no dividend on this date, so it changes nothing)',
    showOthers: (count: string) => `Show the other ${count}`,
  },

  // --- Copilot ------------------------------------------------------------------------
  copilot: {
    close: 'Close Copilot',
    notice:
      'Your questions, and the portfolio data needed to answer them, go to OpenRouter and the AI provider it chooses, ' +
      "which may keep them or train on them. Your name and email aren't sent. Answers can be wrong and aren't " +
      'investment advice.',
    notConfigured:
      "The Copilot isn't configured: it needs a key of OpenRouter. Put it in `.env` as `OPENROUTER_API_KEY`, " +
      'restart the app and reload this page.',
    conversation: 'Conversation',
    introduction: 'Ask about your portfolio or your tickers, such as “How has my portfolio evolved in the last month?”',
    working: 'Working on it…',
    question: 'Question',
    placeholder: 'Ask the Copilot',
    send: 'Send',
    failed: (label: string) => `${label} (failed)`,
    stopped: 'Stopped.',
    tooMuchData: 'This needs too much data. Ask for something simpler, or in parts.',
    tooManySteps: 'This needs too many steps. Ask for something simpler, or in parts.',
    unknownResult:
      'There was no clear answer, so it may or may not have been made. Check the page before trying again.',
    stoppedByChange: 'The conversation has stopped because of the change above.',
    tools: {
      portfolio: (period: string) => `Portfolio, ${period}`,
      transactions: (symbol: string | null) => (symbol ? `Transactions of ${symbol}` : 'Transactions'),
      dividends: (symbol: string | null) => (symbol ? `Dividends received of ${symbol}` : 'Dividends received'),
      expectedDividends: 'Dividends expected',
      alerts: (symbol: string | null) => (symbol ? `Alerts of ${symbol}` : 'Alerts'),
      followed: 'Followed tickers',
      glance: (symbol: string) => `${symbol} at a glance`,
      prices: (symbol: string, period: string) => `Prices of ${symbol}, ${period}`,
      technical: (symbol: string) => `Technical analysis of ${symbol}`,
      indicators: (symbol: string, period: string) => `Indicators of ${symbol}, ${period}`,
      statement: (symbol: string, statement: string) => `${statement} of ${symbol}`,
      tickerDividends: (symbol: string) => `Dividends of ${symbol}`,
      analysts: (symbol: string) => `Analysts on ${symbol}`,
      holders: (symbol: string) => `Holders of ${symbol}`,
      news: (symbol: string) => `News of ${symbol}`,
      transaction: (symbol: string) => `Transaction of ${symbol}`,
      follow: (symbol: string) => `Follow ${symbol}`,
      dividend: (symbol: string, date: string) => `Dividend of ${symbol}, ${date}`,
      file: (format: string) => `Portfolio as a file, ${format}`,
    },
    change: {
      confirm: 'Confirm',
      sending: 'Sending…',
      done: 'Done',
      cancelled: 'Cancelled. Nothing was changed.',
    },
    download: {
      confirm: 'Download',
      sending: 'Preparing the file…',
      done: 'Downloaded. Your browser has the file.',
      cancelled: 'Cancelled. No file was downloaded.',
    },
    record: 'Record this transaction?',
    daysClose: "That day's close",
    inItsCurrency: (price: string) => `${price}, in the ticker's currency`,
    alsoFollowed: (symbol: string) => `You don't follow ${symbol}: it will be followed too.`,
    newData: "If its data isn't stored yet, it will be downloaded from Yahoo Finance.",
    likeSplit: (shares: string, symbol: string, date: string) =>
      `These look like the ${shares} shares that the split of ${symbol} on ${date} already ` +
      'added. If they are the same, they count twice: say so in Transactions, in My portfolio.',
    follow: 'Follow this ticker?',
    alreadyFollowed: (symbol: string) => `The customer already follows ${symbol}.`,
    dividendKind: 'Change how this dividend was received?',
    noDividend: (symbol: string, date: string) =>
      `No dividend of ${symbol} was received with the ex-dividend date ${date}.`,
    recordedDividend:
      'That dividend is recorded as a Scrip dividend transaction, which would have to be deleted first, or changed to another type.',
    downloadFile: 'Download this file?',
    format: 'Format',
    contents: 'Contents',
    wholePortfolio: 'Your whole portfolio',
    wholePortfolioToRead: "Your whole portfolio: a report to read, which can't be imported",
    unprotected: "The file has your financial data and isn't protected: keep it somewhere safe.",
  },
};
