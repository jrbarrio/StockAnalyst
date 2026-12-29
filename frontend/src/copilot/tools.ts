/** What each tool of the Copilot does: the same requests as the pages, and what the model gets of their answers. */
import type {Schemas} from '../api/client';
import * as queries from '../api/queries';
import type {Text, Texts} from '../texts';

type Use = NonNullable<Schemas['CheckedCall']['use']>;
type Name = Use['tool'];
type UseOf<N extends Name> = Extract<Use, {tool: N}>;
export type ConfirmedUse = UseOf<'record_transaction' | 'follow_ticker' | 'set_dividend_kind' | 'export_portfolio'>;
export type ReadingUse = Exclude<Use, ConfirmedUse>;

export function needsConfirmation(use: Use): use is ConfirmedUse {
  return ['record_transaction', 'follow_ticker', 'set_dividend_kind', 'export_portfolio'].includes(use.tool);
}

interface Tool<N extends Name> {
  /** What it looks up, for the customer. */
  label: (use: UseOf<N>, texts: Texts) => string;
  read: (use: UseOf<N>) => Promise<unknown>;
}

const MOST_DATES = 60;
const LONGEST_RESULT = 60_000; // characters; the API accepts no more

const get = queries.lookUp;

const TOOLS: {[N in ReadingUse['tool']]: Tool<N>} = {
  get_portfolio: {
    label: ({period}, {copilot, periods}) => copilot.tools.portfolio(periods[period]),
    read: async ({period}) => {
      const portfolio = await get(queries.portfolioQuery(period));
      return portfolio && {...portfolio, chart: portfolio.chart && evolution(portfolio.chart)};
    },
  },
  list_transactions: {
    label: ({symbol}, {copilot}) => copilot.tools.transactions(symbol ?? null),
    read: async ({symbol}) => (await get(queries.transactionsQuery)).filter(isOf(symbol)),
  },
  get_dividends: {
    label: ({symbol}, {copilot}) => copilot.tools.dividends(symbol ?? null),
    read: async ({symbol}) => {
      const dividends = await get(queries.dividendsQuery);
      return dividends && symbol ? dividendsOf(dividends, symbol) : dividends;
    },
  },
  get_expected_dividends: {
    label: (_, {copilot}) => copilot.tools.expectedDividends,
    read: ({group_by}) => get(queries.projectionQuery(group_by)),
  },
  get_alerts: {
    label: ({symbol}, {copilot}) => copilot.tools.alerts(symbol ?? null),
    read: async ({symbol}) => (await get(queries.alertsQuery)).alerts.filter(isOf(symbol)),
  },
  list_followed_tickers: {label: (_, {copilot}) => copilot.tools.followed, read: () => get(queries.watchlistQuery)},
  get_ticker: {
    label: ({symbol}, {copilot}) => copilot.tools.glance(symbol),
    read: ({symbol}) => get(queries.tickerQuery(symbol)),
  },
  get_prices: {
    label: ({symbol, period}, {copilot, periods}) => copilot.tools.prices(symbol, periods[period]),
    read: async ({symbol, period}) => {
      const prices = await get(queries.pricesQuery(symbol, period));
      if (!prices) return null;
      const {summary, ...series} = without(prices, 'averages');
      return {summary, ...thinned(series)};
    },
  },
  get_technical_analysis: {
    label: ({symbol}, {copilot}) => copilot.tools.technical(symbol),
    read: ({symbol}) => get(queries.technicalQuery(symbol)),
  },
  get_indicators: {
    label: ({symbol, period}, {copilot, periods}) => copilot.tools.indicators(symbol, periods[period]),
    read: async ({symbol, period}) => thinned(await get(queries.indicatorsQuery(symbol, period))),
  },
  get_statement: {
    label: ({symbol, statement}, {copilot, statements}) => copilot.tools.statement(symbol, statements[statement]),
    read: ({symbol, statement, frequency}) => get(queries.statementQuery(symbol, statement, frequency)),
  },
  get_ticker_dividends: {
    label: ({symbol}, {copilot}) => copilot.tools.tickerDividends(symbol),
    read: async ({symbol}) => {
      const dividends = await get(queries.tickerDividendsQuery(symbol));
      const {payments, ...rest} = without(dividends, 'last_year', 'last_two_years');
      const series = {dates: payments.map(({date}) => date), per_share: payments.map(({value}) => value)};
      return {...rest, payments: thinned(series)};
    },
  },
  get_analysts: {
    label: ({symbol}, {copilot}) => copilot.tools.analysts(symbol),
    read: ({symbol}) => get(queries.analystsQuery(symbol)),
  },
  get_holders: {
    label: ({symbol}, {copilot}) => copilot.tools.holders(symbol),
    read: ({symbol}) => get(queries.holdersQuery(symbol)),
  },
  get_news: {
    label: ({symbol}, {copilot}) => copilot.tools.news(symbol),
    read: async ({symbol}) =>
      (await get(queries.newsQuery(symbol))).map(({title, provider, published_at}) => ({
        title,
        provider,
        published_at,
      })),
  },
};
function toolOf(use: ReadingUse) {
  return TOOLS[use.tool] as Tool<ReadingUse['tool']>;
}

export function labelOf(use: ReadingUse): Text {
  return texts => toolOf(use).label(use, texts);
}

/** The result of a tool, as text for the model. */
export async function read(use: ReadingUse) {
  const result = await toolOf(use).read(use);
  if (result === null || (Array.isArray(result) && !result.length)) return 'There is no data.';
  const text = JSON.stringify(result);
  return text.length <= LONGEST_RESULT
    ? text
    : 'There is too much data. Ask for a single ticker, or something narrower.';
}

/** Series by date with at most MOST_DATES of them, always with the first and the last. */
export function thinned<T extends {dates: string[]}>(series: T): T & {note?: string} {
  const count = series.dates.length;
  if (count <= MOST_DATES) return series;
  const kept = Array.from({length: MOST_DATES}, (_, n) => Math.round((n * (count - 1)) / (MOST_DATES - 1)));
  const columns = Object.entries(series).map(([name, values]) => [name, kept.map(index => values[index])]);
  return {
    note: `Only ${MOST_DATES} of the ${count} dates are here, evenly spaced, with the first and the last.`,
    ...Object.fromEntries(columns),
  };
}

function evolution(chart: Schemas['ValueChart']) {
  const {since, ...series} = without(chart, 'stocks', 'days');
  return {since, ...thinned(series)};
}

function dividendsOf({base_currency, by_year, payments, totals}: Schemas['Dividends'], symbol: string) {
  return {
    base_currency,
    years: by_year.years,
    by_year: by_year.by_stock.filter(isOf(symbol)),
    payments: payments.filter(isOf(symbol)),
    totals: totals.filter(isOf(symbol)),
  };
}

function without<T extends object, K extends keyof T>(value: T, ...names: K[]) {
  const kept: Partial<T> = {...value};
  for (const name of names) delete kept[name];
  return kept as Omit<T, K>;
}

function isOf(symbol?: string | null) {
  return (item: {symbol: string | null}) => !symbol || item.symbol === symbol;
}
