/** The changes that the Copilot can make. What the customer confirms comes from the checked arguments of the tool, never
 * from the text of the model. */
import {request} from '../api/client';
import {dividendsQuery, lookUp, makeChange, transactionsQuery, watchlistQuery} from '../api/queries';
import {general, number} from '../format';
import {DIVIDEND_KINDS, TRANSACTION_TYPES} from '../labels';
import type {ChangingUse} from './tools';

export interface Proposal {
  title: string;
  details: [name: string, value: string][];
  note?: string;
  /** Why it can't be made any more, if something changed on the page while the card was waiting. */
  obstacle?: () => Promise<string | null>;
  send: () => Promise<unknown>;
  /** What the customer should know once it is made. */
  remark?: () => Promise<string | null>;
}

type UseOf<N extends ChangingUse['tool']> = Extract<ChangingUse, {tool: N}>;

/** What to call a change that isn't asked for. */
export function nameOf(use: ChangingUse) {
  switch (use.tool) {
    case 'record_transaction':
      return `Transaction of ${use.symbol}`;
    case 'follow_ticker':
      return `Follow ${use.symbol}`;
    case 'set_dividend_kind':
      return `Dividend of ${use.symbol}, ${use.ex_date}`;
  }
}

/** What to ask the customer, or the reason, for the model, why there is nothing to ask. */
export function prepare(use: ChangingUse): Promise<Proposal | string> {
  switch (use.tool) {
    case 'record_transaction':
      return transaction(use);
    case 'follow_ticker':
      return following(use);
    case 'set_dividend_kind':
      return dividendKind(use);
  }
}

async function transaction(use: UseOf<'record_transaction'>): Promise<Proposal> {
  const {symbol, type, date, shares, price} = use;
  const body = {symbol, type, date, shares, price};
  let id: number;
  return {
    title: 'Record this transaction?',
    details: [
      ['Type', TRANSACTION_TYPES[type]],
      ['Ticker', symbol],
      ['Shares', exact(shares)],
      ['Price per share', price == null ? "That day's close" : `${exact(price)}, in the ticker's currency`],
      ['Date', date],
    ],
    note: (await follows(symbol)) ? undefined : `You don't follow ${symbol}: it will be followed too. ${DOWNLOAD}`,
    send: async () => {
      const recorded = await makeChange(() => request('post', '/api/transactions', {body}));
      id = recorded.id;
      return recorded;
    },
    remark: async () => (['buy', 'scrip'].includes(type) ? splitLike(id) : null),
  };
}

async function splitLike(id: number) {
  const split = (await lookUp(transactionsQuery)).find(({looks_recorded_by: purchase}) => purchase?.id === id);
  if (!split) return null;
  return (
    `These look like the ${general(split.shares)} shares that the split of ${split.symbol} on ${split.date} already ` +
    'added. If they are the same, they count twice: say so in Transactions, in My portfolio.'
  );
}

async function following({symbol}: UseOf<'follow_ticker'>): Promise<Proposal | string> {
  if (await follows(symbol)) return `The customer already follows ${symbol}.`;
  return {
    title: 'Follow this ticker?',
    details: [['Ticker', symbol]],
    note: DOWNLOAD,
    send: () => makeChange(() => request('post', '/api/watchlist', {body: {symbol}})),
  };
}

async function dividendKind({symbol, ex_date, kind}: UseOf<'set_dividend_kind'>): Promise<Proposal | string> {
  const found = await changeableDividend(symbol, ex_date);
  if (typeof found === 'string') return found;
  return {
    title: 'Change how this dividend was received?',
    details: [
      ['Ticker', symbol],
      ['Ex-dividend date', ex_date],
      ['Amount', `${number(found.amount)} ${found.currency}`],
      ['Received as', DIVIDEND_KINDS[kind]],
    ],
    obstacle: async () => {
      const still = await changeableDividend(symbol, ex_date);
      return typeof still === 'string' ? still : null;
    },
    send: () =>
      makeChange(() => request('put', '/api/dividends/{symbol}/{ex_date}', {path: {symbol, ex_date}, body: {kind}})),
  };
}

/** What a dividend was worth, or why how it was received can't be changed. */
async function changeableDividend(symbol: string, date: string) {
  const dividends = await lookUp(dividendsQuery);
  const payment = dividends?.payments.find(paid => paid.symbol === symbol && paid.ex_date === date);
  if (!dividends || !payment) return `No dividend of ${symbol} was received with the ex-dividend date ${date}.`;
  if (payment.recorded) {
    return 'That dividend is recorded as a Scrip dividend transaction, which would have to be deleted first, or changed to another type.';
  }
  return {amount: payment.amount, currency: dividends.base_currency};
}

const DOWNLOAD = "If its data isn't stored yet, it will be downloaded from Yahoo Finance.";

async function follows(symbol: string) {
  return (await lookUp(watchlistQuery)).some(ticker => ticker.symbol === symbol);
}

/** Every decimal that is stored: what is confirmed has to be what is recorded. */
function exact(value: number) {
  const text = value > 0 && value < 1e-6 ? value.toFixed(8) : String(value); // which would give an exponent
  const [whole, decimals = ''] = text.split('.');
  return `${number(Number(whole), 0)}.${decimals}`.replace(/\.?0*$/, '');
}
