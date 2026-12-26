/** What the stand-in for the API answers: a customer with two holdings, and a ticker with every kind of data. */
import type {Schemas} from '../api/client';

export const customer: Schemas['Account'] = {
  id: 7,
  display_name: 'Ana Example',
  name: 'Ana Example',
  email: 'ana@example.com',
  created_at: '2026-01-05T10:00:00Z',
  last_login_at: '2026-12-24T09:05:00Z',
};

export const session: Schemas['SessionState'] = {sign_in_configured: true, copilot_configured: true, customer};

export const screen: Schemas['Screen'] = {
  verdict: 'fundamentals met, timing signals pending',
  criteria: [
    {name: 'P/E under 20', group: 'fundamental', met: true, detail: '12.00'},
    {name: 'RSI under 30', group: 'timing', met: false, detail: '55.0'},
    {name: 'Near support', group: 'timing', met: null, detail: 'Not known'},
  ],
  fundamentals_met: 1,
  fundamentals: 1,
  timing_met: 0,
  timing: 2,
  min_timing: 1,
};

export const alerts: Schemas['Alerts'] = {
  alerts: [
    {
      symbol: 'VALUE.MC',
      name: 'Value Iberia',
      owned: true,
      entry_signal: true,
      screen: {...screen, verdict: 'all criteria met', timing_met: 1},
    },
    {symbol: 'PEND.MC', name: null, owned: false, entry_signal: false, screen},
  ],
  totals: {all_met: 1, entry_signals: 1, checked: 2},
};

export const watchlist: Schemas['FollowedTicker'][] = [
  {symbol: 'FLAT.MC', name: 'Flat Iberia', owned: true, change: 0.1, transactions: 2},
  {symbol: 'ACME.MC', name: 'Acme Iberia', owned: false, change: -0.025, transactions: 0},
  {symbol: 'SOLD.MC', name: 'Sold Iberia', owned: false, change: null, transactions: 2},
];

const dates = ['2026-12-21', '2026-12-22', '2026-12-23'];

export const holdings: Schemas['Holding'][] = [
  {
    symbol: 'FLAT.MC',
    name: 'Flat Iberia',
    currency: 'EUR',
    shares: 100,
    avg_cost: 8,
    price: 11,
    cost: 800,
    value: 1100,
    weight: 0.7139,
    dividends: 105,
    scrip_shares: 5,
    total_return: 0.50625,
    day_return: 0.1,
    period_return: 0.15,
  },
  {
    symbol: 'USCO',
    name: null,
    currency: 'USD',
    shares: 10,
    avg_cost: 40,
    price: 49,
    cost: 320,
    value: 441,
    weight: 0.2861,
    dividends: 0,
    scrip_shares: 0,
    total_return: 0.378125,
    day_return: -0.02,
    period_return: null,
  },
];

export const chart: Schemas['ValueChart'] = {
  dates,
  total: [1450, 1450, 1541],
  with_dividends: [1555, 1555, 1646],
  net_invested: [1120, 1120, 1120],
  dividends: [105, 105, 105],
  gain: [-20, 435, 526],
  stocks: [
    {symbol: 'FLAT.MC', name: 'Flat Iberia', position: 0, values: [1000, 1000, 1100]},
    {symbol: 'USCO', name: 'Dollar <b>Company</b>', position: 1, values: [450, 450, 441]},
  ],
  since: '2024-10-15',
  days: 800,
};

export const portfolio: Schemas['Portfolio'] = {
  period: '1y',
  base_currency: 'EUR',
  as_of: '2026-12-23',
  waiting_for: ['LATE.MC'],
  figures: {
    value: 1541,
    day_change: 91,
    day_return: 0.0628,
    period_gain: 150,
    period_return: 0.11,
    period_dividends: 50,
    total_gain: 526,
    total_return: 0.4696,
    net_invested: 1120,
    dividends_collected: 105,
    dividends_last_year: 50,
    dividend_yield: 0.0324,
    scrip_value: 55,
    purchased_gain: 366,
    realized_gain: 12,
  },
  growth: {
    last_12_months: 0.12,
    annualized: 0.18,
    last_12_months_on_invested: null,
    annualized_on_invested: 0.19,
    since: '2024-10-15',
    year_ago: '2025-12-23',
    as_of: '2026-12-23',
    under_a_year: false,
  },
  holdings,
  chart,
};

export const transactions: Schemas['Transaction'][] = [
  {
    id: 2,
    symbol: 'FLAT.MC',
    type: 'scrip',
    recorded_type: 'scrip',
    date: '2026-09-20',
    shares: 5,
    price: 10,
    amount: 50,
    split_ratio: null,
    counted: null,
    shares_left_out: null,
    looks_recorded_by: null,
  },
  {
    id: null,
    symbol: 'SPLT.MC',
    type: 'split',
    recorded_type: null,
    date: '2025-12-24',
    shares: 14,
    price: 0,
    amount: null,
    split_ratio: 3,
    counted: true,
    shares_left_out: null,
    looks_recorded_by: null,
  },
  {
    id: 1,
    symbol: 'FLAT.MC',
    type: 'buy',
    recorded_type: 'buy',
    date: '2024-10-15',
    shares: 100,
    price: 8,
    amount: 800,
    split_ratio: null,
    counted: null,
    shares_left_out: null,
    looks_recorded_by: null,
  },
];

export const dividends: Schemas['Dividends'] = {
  base_currency: 'EUR',
  figures: {collected: 155, last_year: 50, dividend_yield: 0.0324, as_shares: 52.5},
  by_year: {
    years: [2025, 2026],
    by_stock: [
      {symbol: 'FLAT.MC', name: 'Flat Iberia', position: 0, kind: 'cash', amounts: [105, 0]},
      {symbol: 'FLAT.MC', name: 'Flat Iberia', position: 0, kind: 'scrip', amounts: [0, 52.5]},
      {symbol: 'DIVI.MC', name: 'Dividend Iberia', position: 1, kind: 'cash', amounts: [0, 50]},
    ],
    cash: [105, 50],
    scrip: [0, 52.5],
    total: [105, 102.5],
  },
  payments: [
    {
      symbol: 'FLAT.MC',
      name: 'Flat Iberia',
      ex_date: '2026-09-15',
      shares: 105,
      per_share: 0.5,
      amount: 52.5,
      kind: 'scrip',
      recorded: true,
    },
    {
      symbol: 'DIVI.MC',
      name: 'Dividend Iberia',
      ex_date: '2026-07-27',
      shares: 50,
      per_share: 1,
      amount: 50,
      kind: 'cash',
      recorded: false,
    },
  ],
  totals: [
    {symbol: null, payments: 2, cash: 50, scrip: 52.5, suggested: 0},
    {symbol: 'DIVI.MC', payments: 1, cash: 50, scrip: 0, suggested: 0},
    {symbol: 'FLAT.MC', payments: 1, cash: 0, scrip: 52.5, suggested: 0},
  ],
};

const expected = {symbol: 'DIVI.MC', ex_date: '2027-07-27', shares: 50, per_share: 1, amount: 50};

export const projection: Schemas['ProjectedDividends'] = {
  base_currency: 'EUR',
  end: '2027-12-31',
  total: 102.5,
  next_12_months: 102.5,
  forward_yield: 0.0665,
  next_payment: expected,
  payments: [
    expected,
    {...expected, symbol: 'FLAT.MC', ex_date: '2027-09-15', shares: 105, per_share: 0.5, amount: 52.5},
  ],
  group_by: 'month',
  periods: ['2027-07-01', '2027-08-01', '2027-09-01'],
  stocks: [
    {symbol: 'FLAT.MC', name: 'Flat Iberia', position: 0, amounts: [0, 0, 52.5]},
    {symbol: 'DIVI.MC', name: 'Dividend Iberia', position: 1, amounts: [50, 0, 0]},
  ],
  per_period: [50, 0, 52.5],
};

const nextDividend = {per_share: 0.22, ex_date: '2027-01-13', pay_date: '2027-01-23', estimated: false};

export const ticker: Schemas['Ticker'] = {
  symbol: 'ACME.MC',
  loaded_at: '2026-12-24T08:30:00Z',
  price_date: '2026-12-23',
  details: {
    name: 'Acme Iberia, S.A.',
    exchange: 'Madrid',
    currency: 'EUR',
    figures: {
      price: 20.5,
      change: 0.5,
      change_rate: 0.025,
      fifty_two_week_low: 15.25,
      fifty_two_week_high: 22.75,
      volume: 1_500_000,
      average_volume: 2_500_000,
      market_cap: 4.56e9,
      dividend_yield_pct: 4.35,
      trailing_pe: 12.34,
      forward_pe: 11.22,
      trailing_eps: 1.66,
      price_to_book: 1.75,
      beta: 0.85,
    },
    glance: {
      screen,
      trend: 'bullish',
      rsi: 55,
      rsi_zone: 'neutral',
      target: 25,
      target_change: 0.22,
      next_dividend: nextDividend,
      shares: 10,
      value: 205,
    },
    profile: {
      long_business_summary: 'Acme makes everything a coyote needs.',
      website: 'https://acme.example',
      sector: 'Industrials',
      industry: 'Tools',
      country: 'Spain',
      city: null,
      full_time_employees: 12345,
    },
    statistics: {
      enterprise_value: 5.5e9,
      enterprise_to_ebitda: 6.78,
      enterprise_to_revenue: 1.11,
      price_to_sales_trailing_12m: 0.95,
      trailing_peg_ratio: 1.45,
      profit_margins: 0.1234,
      operating_margins: 0.1567,
      return_on_assets: 0.0456,
      return_on_equity: 0.1789,
      revenue_growth: 0.0321,
      total_cash: 7.5e8,
      total_debt: 1.69e9,
      debt_to_equity: 65.4,
      current_ratio: 1.23,
      free_cashflow: 3.21e8,
    },
  },
};

export const prices: Schemas['Prices'] = {
  dates,
  open: [19, 20, 20],
  high: [20, 21, 21],
  low: [18, 19, 19.5],
  close: [19.5, 20, 20.5],
  adj_close: [19.5, 20, 20.5],
  volume: [1000, 2000, 1500],
  averages: {
    dates,
    lines: [
      {window: 20, values: [19, 19, 19]},
      {window: 50, values: [18, 18, 18]},
      {window: 200, values: [17, 17, 17]},
    ],
  },
  summary: {change: 0.0513, high: 21, low: 18, last: 20.5, last_date: '2026-12-23'},
};

export const technical: Schemas['Technical'] = {
  signals: {
    as_of: '2026-12-23',
    price: 20.5,
    sma50: 18,
    sma200: 17,
    trend: 'bullish',
    rsi: 55,
    rsi_zone: 'neutral',
    adx: 30,
    adx_strength: 'strong',
    bb_upper: 22,
    bb_middle: 20,
    bb_lower: 18,
    bb_position: 'upper half',
    ema_signal: 'bullish',
    ema_cross_days: 12,
    year_low: 15.25,
    year_high: 22.75,
    target: 22.75,
    target_change: 0.11,
  },
  risk: {annual_return: 0.15, volatility: 0.2, sharpe: 0.75, sortino: 1.1, max_drawdown: -0.12, avg_drawdown_days: 14},
  summary: 'The price is above both averages.',
  key_risk: 'A fall below 18.00',
  catalyst: 'The next dividend',
  screen,
};

export const indicators: Schemas['Indicators'] = {
  dates,
  close: [19.5, 20, 20.5],
  ema12: [19, 19, 20],
  ema26: [18, 18, 19],
  sma50: [18, 18, 18],
  sma200: [17, 17, 17],
  bb_upper: [22, 22, 22],
  bb_lower: [18, 18, 18],
  rsi: [50, 52, 55],
  adx: [28, 29, 30],
};

export const statement: Schemas['FinancialStatement'] = {
  periods: ['2025-12-31', '2024-12-31'],
  lines: [
    {name: 'Total Revenue', values: [2e9, 1.9e9]},
    {name: 'Tax Provision', values: [1e8, null]},
  ],
};

export const tickerDividends: Schemas['TickerDividends'] = {
  payments: [
    {date: '2025-10-25', value: 0.2},
    {date: '2026-10-25', value: 0.22},
  ],
  last_year: [{date: '2026-10-25', value: 0.22}],
  last_two_years: [
    {date: '2025-10-25', value: 0.2},
    {date: '2026-10-25', value: 0.22},
  ],
  per_year: [
    {year: 2025, per_share: 0.2},
    {year: 2026, per_share: 0.22},
  ],
  this_year: 2026,
  annual_rate: 0.3,
  five_year_avg_yield_pct: 3.95,
  payout_ratio: 0.45,
  ex_dividend_date: '2027-01-13',
  next_dividend: nextDividend,
  splits: [{date: '2023-12-20', value: 2}],
};

export const analysts: Schemas['Analysts'] = {
  consensus: 'strong_buy',
  opinions: 18,
  targets: {mean: 25, low: 18, high: 30, upside: 0.22},
  trends: [
    {period: '-1m', months_ago: 1, strong_buy: 4, buy: 6, hold: 4, sell: 2, strong_sell: 1},
    {period: '0m', months_ago: 0, strong_buy: 5, buy: 6, hold: 4, sell: 2, strong_sell: 1},
  ],
};

export const holders: Schemas['Holders'] = {
  major: [{name: 'insidersPercentHeld', value: 0.05}],
  institutional: [
    {
      holder: 'Fund 0',
      date_reported: '2026-09-25',
      pct_held: 0.05,
      shares: 50_000,
      value: 1e6,
      pct_change: null,
    },
  ],
};

export const news: Schemas['NewsArticle'][] = [
  {
    id: 'n0',
    title: 'Acme opens a factory',
    url: 'https://news.example/0',
    provider: 'Example Wire',
    published_at: '2026-12-22T07:05:00Z',
  },
  {id: 'n1', title: 'A dangerous link', url: 'javascript:alert(1)', provider: null, published_at: null},
];

const details = {
  '': ticker,
  '/prices': prices,
  '/technical': technical,
  '/indicators': indicators,
  '/statements/income_stmt/annual': statement,
  '/statements/income_stmt/quarterly': {periods: [], lines: []} satisfies Schemas['FinancialStatement'],
  '/dividends': tickerDividends,
  '/analysts': analysts,
  '/holders': holders,
  '/news': news,
};

export const answers: Record<string, unknown> = {
  'GET /api/session': session,
  'GET /api/alerts': alerts,
  'GET /api/watchlist': watchlist,
  'GET /api/portfolio': portfolio,
  'GET /api/transactions': transactions,
  'GET /api/dividends': dividends,
  'GET /api/dividends/projection': projection,
  ...Object.fromEntries(Object.entries(details).map(([path, data]) => [`GET /api/tickers/ACME.MC${path}`, data])),
  'GET /api/tickers/FLAT.MC': {symbol: 'FLAT.MC', loaded_at: ticker.loaded_at, price_date: null, details: null},
};
