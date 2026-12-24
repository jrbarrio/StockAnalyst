/** The changes that the Copilot can make. What the customer confirms comes from the checked arguments of the tool, never
 * from the text of the model. */
import {request} from '../api/client';
import {dividendsQuery, lookUp, makeChange, watchlistQuery} from '../api/queries';
import {number} from '../format';
import {DIVIDEND_KINDS, TRANSACTION_TYPES} from '../labels';
import type {ChangingUse} from './tools';

export interface Proposal {
  title: string;
  details: [name: string, value: string][];
  note?: string;
  send: () => Promise<unknown>;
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
    send: () => makeChange(() => request('post', '/api/transactions', {body})),
  };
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
  const dividends = await lookUp(dividendsQuery);
  const payment = dividends?.payments.find(paid => paid.symbol === symbol && paid.ex_date === ex_date);
  if (!payment) return `The customer received no dividend of ${symbol} with the ex-dividend date ${ex_date}.`;
  if (payment.recorded) {
    return 'That dividend is recorded as a Scrip dividend transaction: the customer would have to delete it first.';
  }
  return {
    title: 'Change how this dividend was received?',
    details: [
      ['Ticker', symbol],
      ['Ex-dividend date', ex_date],
      ['Amount', `${number(payment.amount)} ${dividends!.base_currency}`],
      ['Received as', DIVIDEND_KINDS[kind]],
    ],
    send: () =>
      makeChange(() => request('put', '/api/dividends/{symbol}/{ex_date}', {path: {symbol, ex_date}, body: {kind}})),
  };
}

const DOWNLOAD = "If its data isn't stored yet, it will be downloaded from Yahoo Finance.";

async function follows(symbol: string) {
  return (await lookUp(watchlistQuery)).some(ticker => ticker.symbol === symbol);
}

/** Every decimal that is stored: what is confirmed has to be what is recorded. */
function exact(value: number) {
  return number(value, 8).replace(/\.?0+$/, '');
}
