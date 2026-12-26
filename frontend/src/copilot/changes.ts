/** What the Copilot does only if the customer confirms it: changes, and downloading a file. What they confirm comes from the
 * checked arguments of the tool, never from the text of the model. */
import {request} from '../api/client';
import {dividendsQuery, exportPortfolio, lookUp, makeChange, transactionsQuery, watchlistQuery} from '../api/queries';
import {general, number} from '../format';
import {DIVIDEND_KINDS, EXPORT_FORMATS, TRANSACTION_TYPES} from '../labels';
import type {ConfirmedUse} from './tools';

/** How to tell what happens with a proposal. */
interface Words {
  confirm: string;
  sending: string;
  done: string;
  cancelled: string;
  /** For the model. */
  declined: string;
  confirmed: string;
  remembered: string;
}

export interface Proposal {
  title: string;
  details: [name: string, value: string][];
  note?: string;
  /** Why it can't be made any more, if something changed on the page while the card was waiting. */
  obstacle?: () => Promise<string | null>;
  send: (signal: AbortSignal) => Promise<unknown>;
  /** Without changing anything, it can be stopped halfway, and if it fails there is no doubt of what was done. */
  changesData: boolean;
  words: Words;
  /** What the customer should know once it is made. */
  remark?: () => Promise<string | null>;
}

const CHANGE = {
  changesData: true,
  words: {
    confirm: 'Confirm',
    sending: 'Sending…',
    done: 'Done',
    cancelled: 'Cancelled. Nothing was changed.',
    declined: 'The customer declined: nothing was changed.',
    confirmed: 'The customer confirmed it and the change is made.',
    remembered: 'The customer confirmed this change and it is made:',
  },
};
const DOWNLOAD = {
  changesData: false,
  words: {
    confirm: 'Download',
    sending: 'Preparing the file…',
    done: 'Downloaded. Your browser has the file.',
    cancelled: 'Cancelled. No file was downloaded.',
    declined: 'The customer declined: no file was downloaded.',
    confirmed:
      "The customer pressed Download and their browser has received the file: there is nothing left to press. You can't see what it has.",
    remembered: 'The customer pressed Download, and this file was handed to their browser:',
  },
};

type UseOf<N extends ConfirmedUse['tool']> = Extract<ConfirmedUse, {tool: N}>;

/** What to call something that isn't asked for. */
export function nameOf(use: ConfirmedUse) {
  switch (use.tool) {
    case 'record_transaction':
      return `Transaction of ${use.symbol}`;
    case 'follow_ticker':
      return `Follow ${use.symbol}`;
    case 'set_dividend_kind':
      return `Dividend of ${use.symbol}, ${use.ex_date}`;
    case 'export_portfolio':
      return `Portfolio as a file, ${EXPORT_FORMATS[use.format]}`;
  }
}

/** What to ask the customer, or the reason, for the model, why there is nothing to ask. */
export function prepare(use: ConfirmedUse): Promise<Proposal | string> {
  switch (use.tool) {
    case 'record_transaction':
      return transaction(use);
    case 'follow_ticker':
      return following(use);
    case 'set_dividend_kind':
      return dividendKind(use);
    case 'export_portfolio':
      return exporting(use);
  }
}

async function transaction(use: UseOf<'record_transaction'>): Promise<Proposal> {
  const {symbol, type, date, shares, price} = use;
  const body = {symbol, type, date, shares, price};
  let id: number;
  return {
    ...CHANGE,
    title: 'Record this transaction?',
    details: [
      ['Type', TRANSACTION_TYPES[type]],
      ['Ticker', symbol],
      ['Shares', exact(shares)],
      ['Price per share', price == null ? "That day's close" : `${exact(price)}, in the ticker's currency`],
      ['Date', date],
    ],
    note: (await follows(symbol)) ? undefined : `You don't follow ${symbol}: it will be followed too. ${NEW_DATA}`,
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
    ...CHANGE,
    title: 'Follow this ticker?',
    details: [['Ticker', symbol]],
    note: NEW_DATA,
    send: () => makeChange(() => request('post', '/api/watchlist', {body: {symbol}})),
  };
}

async function dividendKind({symbol, ex_date, kind}: UseOf<'set_dividend_kind'>): Promise<Proposal | string> {
  const found = await changeableDividend(symbol, ex_date);
  if (typeof found === 'string') return found;
  return {
    ...CHANGE,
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

async function exporting({format}: UseOf<'export_portfolio'>): Promise<Proposal | string> {
  if (!(await lookUp(transactionsQuery)).length) return 'There are no transactions to export.';
  return {
    ...DOWNLOAD,
    title: 'Download this file?',
    details: [
      ['Format', EXPORT_FORMATS[format]],
      ['Contents', format === 'pdf' ? `${CONTENTS}: a report to read, which can't be imported` : CONTENTS],
    ],
    note: "The file has your financial data and isn't protected: keep it somewhere safe.",
    send: signal => exportPortfolio(format, signal),
  };
}

const CONTENTS = 'Your whole portfolio';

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

const NEW_DATA = "If its data isn't stored yet, it will be downloaded from Yahoo Finance.";

async function follows(symbol: string) {
  return (await lookUp(watchlistQuery)).some(ticker => ticker.symbol === symbol);
}

/** Every decimal that is stored: what is confirmed has to be what is recorded. */
function exact(value: number) {
  const text = value > 0 && value < 1e-6 ? value.toFixed(8) : String(value); // which would give an exponent
  const [whole, decimals = ''] = text.split('.');
  return `${number(Number(whole), 0)}.${decimals}`.replace(/\.?0*$/, '');
}
