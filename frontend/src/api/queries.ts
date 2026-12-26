/** What the pages ask for, and for how long each answer is good. */
import {
  CancelledError,
  type FetchQueryOptions,
  MutationCache,
  QueryCache,
  QueryClient,
  queryOptions,
  useMutation,
} from '@tanstack/react-query';
import type {PERIODS, PeriodLabel} from '../components/periods';
import {
  ApiError,
  type ExportFormat,
  request,
  requestPortfolioFile,
  save,
  type Schemas,
  setShownCustomer,
  stopsThePage,
} from './client';
import {currentOutage, setOutage} from './outage';

const MINUTE = 60 * 1000;
type Period = (typeof PERIODS)[PeriodLabel];

export const queryClient = new QueryClient({
  queryCache: new QueryCache({onError: noticeError}),
  mutationCache: new MutationCache({onError: noticeError}),
  defaultOptions: {queries: {retry: false, refetchOnWindowFocus: false}},
});

/** Errors that concern the whole page, whatever part of it asked. */
export function noticeError(error: Error) {
  if (!(error instanceof ApiError)) return;
  if (stopsThePage(error)) setOutage(error);
  if (error.code === 'not_signed_in') void queryClient.invalidateQueries({queryKey: sessionQuery.queryKey});
}

export const sessionQuery = queryOptions({
  queryKey: ['session'],
  queryFn: loadSession,
  staleTime: Infinity,
});

async function loadSession() {
  const session = await request('get', '/api/session', {});
  if (session.customer) setShownCustomer(session.customer.id);
  return session;
}

export const alertsQuery = queryOptions({queryKey: ['alerts'], queryFn: () => request('get', '/api/alerts', {})});

export const watchlistQuery = queryOptions({
  queryKey: ['watchlist'],
  queryFn: () => request('get', '/api/watchlist', {}),
});

export const portfolioQuery = (period: Period) =>
  queryOptions({
    queryKey: ['portfolio', period],
    queryFn: () => request('get', '/api/portfolio', {query: {period}}),
  });

export const transactionsQuery = queryOptions({
  queryKey: ['transactions'],
  queryFn: () => request('get', '/api/transactions', {}),
});

export const dividendsQuery = queryOptions({
  queryKey: ['dividends'],
  queryFn: () => request('get', '/api/dividends', {}),
});

export const projectionQuery = (group: Schemas['ProjectedDividends']['group_by']) =>
  queryOptions({
    queryKey: ['projection', group],
    queryFn: () => request('get', '/api/dividends/projection', {query: {group_by: group}}),
  });

// The details of a ticker change only when its data is loaded again, usually once a day.
const DETAILS = {staleTime: 15 * MINUTE, gcTime: 15 * MINUTE};

export const tickerQuery = (symbol: string) =>
  queryOptions({
    queryKey: ['ticker', symbol],
    queryFn: () => request('get', '/api/tickers/{symbol}', {path: {symbol}}),
    ...DETAILS,
  });

export const pricesQuery = (symbol: string, period: Period) =>
  queryOptions({
    queryKey: ['prices', symbol, period],
    queryFn: () => request('get', '/api/tickers/{symbol}/prices', {path: {symbol}, query: {period}}),
    ...DETAILS,
  });

export const technicalQuery = (symbol: string) =>
  queryOptions({
    queryKey: ['technical', symbol],
    queryFn: () => request('get', '/api/tickers/{symbol}/technical', {path: {symbol}}),
    ...DETAILS,
  });

export const indicatorsQuery = (symbol: string, period: Period) =>
  queryOptions({
    queryKey: ['indicators', symbol, period],
    queryFn: () => request('get', '/api/tickers/{symbol}/indicators', {path: {symbol}, query: {period}}),
    ...DETAILS,
  });

export const statementQuery = (symbol: string, statement: Schemas['Statement'], frequency: Schemas['Frequency']) =>
  queryOptions({
    queryKey: ['statement', symbol, statement, frequency],
    queryFn: () =>
      request('get', '/api/tickers/{symbol}/statements/{statement}/{frequency}', {
        path: {symbol, statement, frequency},
      }),
    ...DETAILS,
  });

export const tickerDividendsQuery = (symbol: string) =>
  queryOptions({
    queryKey: ['ticker dividends', symbol],
    queryFn: () => request('get', '/api/tickers/{symbol}/dividends', {path: {symbol}}),
    ...DETAILS,
  });

export const analystsQuery = (symbol: string) =>
  queryOptions({
    queryKey: ['analysts', symbol],
    queryFn: () => request('get', '/api/tickers/{symbol}/analysts', {path: {symbol}}),
    ...DETAILS,
  });

export const holdersQuery = (symbol: string) =>
  queryOptions({
    queryKey: ['holders', symbol],
    queryFn: () => request('get', '/api/tickers/{symbol}/holders', {path: {symbol}}),
    ...DETAILS,
  });

export const newsQuery = (symbol: string) =>
  queryOptions({
    queryKey: ['news', symbol],
    queryFn: () => request('get', '/api/tickers/{symbol}/news', {path: {symbol}}),
    ...DETAILS,
  });

/** What a query gives, outside a component. A change discards what is being asked for too: then it is asked for again. */
export async function lookUp<Data, Kept, Key extends readonly unknown[]>(
  query: FetchQueryOptions<Data, Error, Kept, Key>,
): Promise<Kept> {
  for (;;) {
    try {
      return await queryClient.fetchQuery(query);
    } catch (error) {
      if (!(error instanceof CancelledError)) throw error;
    }
  }
}

/** A change to the customer's data. Whatever the pages keep may be wrong after it, also if it failed: something changed in
 * another tab can be the reason, or its ticker is followed now (GAP-05). An error that stops the page has nothing to show,
 * and trying again asks for everything. */
export function useChange<Input, Output>(change: (input: Input) => Promise<Output>) {
  return useMutation({
    mutationFn: change,
    onSuccess: discardKeptData,
    onError: error => (error instanceof ApiError && stopsThePage(error) ? undefined : discardKeptData()),
  });
}

/** The same outside a component. */
export async function makeChange<Output>(change: () => Promise<Output>) {
  try {
    return await change();
  } catch (error) {
    noticeError(error as Error);
    throw error;
  } finally {
    void discardKeptData(); // also if it failed: it may have been made, or its ticker followed (GAP-05)
  }
}

/** Saves the portfolio as a file, unless it is stopped, or another account signs in, before it arrives. What is kept is read
 * again only if it fails: there may be nothing to export any more. */
export async function exportPortfolio(format: ExportFormat, signal?: AbortSignal) {
  try {
    const file = await requestPortfolioFile(format, signal);
    signal?.throwIfAborted();
    const outage = currentOutage();
    if (outage?.code === 'customer_changed') throw outage;
    save(file);
  } catch (error) {
    const problem = error instanceof ApiError ? error : new ApiError('internal', 'Something went wrong.');
    if (!signal?.aborted) {
      noticeError(problem);
      void discardKeptData();
    }
    throw problem;
  }
}

export function discardKeptData() {
  queryClient.removeQueries({type: 'inactive'});
  return queryClient.invalidateQueries();
}
