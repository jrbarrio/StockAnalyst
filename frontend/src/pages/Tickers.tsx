import {useQuery} from '@tanstack/react-query';
import {useNavigate, useSearchParams} from 'react-router';
import {tickerAddress} from '../addresses';
import type {Schemas} from '../api/client';
import {ApiError, request} from '../api/client';
import {queryClient, useChange, watchlistQuery} from '../api/queries';
import {InSidebar} from '../components/Layout';
import {Loaded} from '../components/Loaded';
import {Message} from '../components/Message';
import {TickerLists} from './TickerLists';
import {About, TickerDetails} from './ticker/TickerDetails';

type Ticker = Schemas['FollowedTicker'];

/** The followed tickers in the sidebar, and the details of the one in the address in the main area. */
export function Tickers() {
  return <Loaded query={useQuery(watchlistQuery)}>{tickers => <Followed tickers={tickers} />}</Loaded>;
}

function Followed({tickers}: {tickers: Ticker[]}) {
  const [parameters] = useSearchParams();
  const navigate = useNavigate();
  const remove = useChange(({symbol, transactions}: Ticker) =>
    request('delete', '/api/watchlist/{symbol}', {path: {symbol}, query: {transactions}}),
  );
  const asked = parameters.get('symbol');
  const first = tickers.find(ticker => ticker.owned) ?? tickers[0];
  const selected = tickers.find(ticker => ticker.symbol === asked) ?? first;

  async function stopFollowing(ticker: Ticker) {
    try {
      await remove.mutateAsync(ticker);
    } catch (error) {
      if (error instanceof ApiError && error.code === 'transactions_changed') {
        void queryClient.invalidateQueries({queryKey: watchlistQuery.queryKey}); // to ask again with the right number
      }
      throw error;
    }
    if (ticker.symbol === asked) void navigate('/stock', {replace: true});
  }

  return (
    <>
      <TickerLists
        tickers={tickers}
        selected={selected?.symbol}
        onSelect={symbol => navigate(tickerAddress(symbol))}
        onRemove={stopFollowing}
        problem={remove.error?.message}
      />
      {selected ? (
        <TickerDetails symbol={selected.symbol} />
      ) : (
        <div className="stack">
          <InSidebar>
            <About />
          </InSidebar>
          <h1>Welcome to StockAnalyst</h1>
          <Message>
            You are not following any tickers yet. Add one to watch in the sidebar, or record the stocks you own in the
            Transactions tab of My portfolio.
          </Message>
        </div>
      )}
    </>
  );
}
