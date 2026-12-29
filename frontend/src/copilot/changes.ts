/** What the Copilot does only if the customer confirms it: changes, and downloading a file. What they confirm comes from the
 * checked arguments of the tool, never from the text of the model, with every decimal that will be recorded. */
import {request} from '../api/client';
import {dividendsQuery, exportPortfolio, lookUp, makeChange, transactionsQuery, watchlistQuery} from '../api/queries';
import {exact, general, number} from '../format';
import {EXPORT_FORMATS} from '../labels';
import type {ConfirmedUse} from './tools';
import type {Text, Texts} from '../texts';

export interface Proposal {
  title: Text;
  details: (texts: Texts) => [name: string, value: string][];
  note?: Text;
  /** Why it can't be made any more, if something changed on the page while the card was waiting. */
  obstacle?: () => Promise<Text | null>;
  send: (signal: AbortSignal) => Promise<unknown>;
  /** Without changing anything, it can be stopped halfway, and if it fails there is no doubt of what was done. */
  changesData: boolean;
  /** What the customer should know once it is made. */
  remark?: () => Promise<Text | null>;
}

/** How to tell the model what happened with a proposal, always in English. */
export function forTheModel({changesData}: Proposal) {
  return changesData
    ? {
        declined: 'The customer declined: nothing was changed.',
        confirmed: 'The customer confirmed it and the change is made.',
        remembered: 'The customer confirmed this change and it is made:',
      }
    : {
        declined: 'The customer declined: no file was downloaded.',
        confirmed:
          "The customer pressed Download and their browser has received the file: there is nothing left to press. You can't see what it has.",
        remembered: 'The customer pressed Download, and this file was handed to their browser:',
      };
}

type UseOf<N extends ConfirmedUse['tool']> = Extract<ConfirmedUse, {tool: N}>;

/** What to call something that isn't asked for. */
export function nameOf(use: ConfirmedUse): Text {
  switch (use.tool) {
    case 'record_transaction':
      return ({copilot}) => copilot.tools.transaction(use.symbol);
    case 'follow_ticker':
      return ({copilot}) => copilot.tools.follow(use.symbol);
    case 'set_dividend_kind':
      return ({copilot}) => copilot.tools.dividend(use.symbol, use.ex_date);
    case 'export_portfolio':
      return ({copilot}) => copilot.tools.file(EXPORT_FORMATS[use.format]);
  }
}

/** What to ask the customer, or the reason, for the model, why there is nothing to ask. */
export function prepare(use: ConfirmedUse): Promise<Proposal | Text> {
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
    changesData: true,
    title: ({copilot}) => copilot.record,
    details: ({words, transactionTypes, copilot}) => [
      [words.type, transactionTypes[type]],
      [words.ticker, symbol],
      [words.shares, exact(shares)],
      [words.pricePerShare, price == null ? copilot.daysClose : copilot.inItsCurrency(exact(price))],
      [words.date, date],
    ],
    note: (await follows(symbol)) ? undefined : ({copilot}) => `${copilot.alsoFollowed(symbol)} ${copilot.newData}`,
    send: async () => {
      const recorded = await makeChange(() => request('post', '/api/transactions', {body}));
      id = recorded.id;
      return recorded;
    },
    remark: async () => (['buy', 'scrip'].includes(type) ? splitLike(id) : null),
  };
}

async function splitLike(id: number): Promise<Text | null> {
  const split = (await lookUp(transactionsQuery)).find(({looks_recorded_by: purchase}) => purchase?.id === id);
  if (!split) return null;
  return ({copilot}) => copilot.likeSplit(general(split.shares), split.symbol, split.date);
}

async function following({symbol}: UseOf<'follow_ticker'>): Promise<Proposal | Text> {
  if (await follows(symbol)) return ({copilot}) => copilot.alreadyFollowed(symbol);
  return {
    changesData: true,
    title: ({copilot}) => copilot.follow,
    details: ({words}) => [[words.ticker, symbol]],
    note: ({copilot}) => copilot.newData,
    send: () => makeChange(() => request('post', '/api/watchlist', {body: {symbol}})),
  };
}

async function dividendKind({symbol, ex_date, kind}: UseOf<'set_dividend_kind'>): Promise<Proposal | Text> {
  const found = await changeableDividend(symbol, ex_date);
  if (typeof found === 'function') return found;
  return {
    changesData: true,
    title: ({copilot}) => copilot.dividendKind,
    details: ({words, dividendKinds}) => [
      [words.ticker, symbol],
      [words.exDividendDate, ex_date],
      [words.amount, `${number(found.amount)} ${found.currency}`],
      [words.receivedAs, dividendKinds[kind]],
    ],
    obstacle: async () => {
      const still = await changeableDividend(symbol, ex_date);
      return typeof still === 'function' ? still : null;
    },
    send: () =>
      makeChange(() => request('put', '/api/dividends/{symbol}/{ex_date}', {path: {symbol, ex_date}, body: {kind}})),
  };
}

async function exporting({format}: UseOf<'export_portfolio'>): Promise<Proposal | Text> {
  if (!(await lookUp(transactionsQuery)).length) return texts => texts.errors.nothingToExport;
  return {
    changesData: false,
    title: ({copilot}) => copilot.downloadFile,
    details: ({copilot}) => [
      [copilot.format, EXPORT_FORMATS[format]],
      [copilot.contents, format === 'pdf' ? copilot.wholePortfolioToRead : copilot.wholePortfolio],
    ],
    note: ({copilot}) => copilot.unprotected,
    send: signal => exportPortfolio(format, signal),
  };
}

/** What a dividend was worth, or why how it was received can't be changed. */
async function changeableDividend(symbol: string, date: string): Promise<{amount: number; currency: string} | Text> {
  const dividends = await lookUp(dividendsQuery);
  const payment = dividends?.payments.find(paid => paid.symbol === symbol && paid.ex_date === date);
  if (!dividends || !payment) return ({copilot}) => copilot.noDividend(symbol, date);
  if (payment.recorded) return ({copilot}) => copilot.recordedDividend;
  return {amount: payment.amount, currency: dividends.base_currency};
}

async function follows(symbol: string) {
  return (await lookUp(watchlistQuery)).some(ticker => ticker.symbol === symbol);
}
