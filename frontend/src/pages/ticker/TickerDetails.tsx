import {useQuery} from '@tanstack/react-query';
import type {Schemas} from '../../api/client';
import {tickerQuery} from '../../api/queries';
import {InSidebar} from '../../components/Layout';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {Metric, Metrics} from '../../components/Metric';
import {Tabs} from '../../components/Tabs';
import {big, day, localDate, localTime, number, percentage, signed, signedPercent} from '../../format';
import {useRemembered} from '../../remembered';
import {Analysts} from './Analysts';
import {AtAGlance} from './AtAGlance';
import {Dividends} from './Dividends';
import {Financials} from './Financials';
import {Holders} from './Holders';
import {News} from './News';
import {PriceChart} from './PriceChart';
import {Profile} from './Profile';
import {Technical} from './Technical';

export function TickerDetails({symbol}: {symbol: string}) {
  const query = useQuery(tickerQuery(symbol));
  return (
    <>
      <InSidebar>
        {query.data?.details && <SideFigures figures={query.data.details.figures} />}
        <About ticker={query.data} />
      </InSidebar>
      <Loaded query={query} waiting={`Loading ${symbol}…`}>
        {ticker =>
          ticker.details ? (
            <Details key={symbol} symbol={symbol} priceDate={ticker.price_date} details={ticker.details} />
          ) : (
            <Message kind="error">{`No data found for "${symbol}".`}</Message>
          )
        }
      </Loaded>
    </>
  );
}

export function About({ticker}: {ticker?: Schemas['Ticker']}) {
  return (
    <>
      <hr />
      <div className="stack caption">
        <p>
          Data from Yahoo Finance via yfinance, stored in Postgres. Refresh it with <code>make load</code>.
        </p>
        {ticker && (
          <p>{`${ticker.symbol} data loaded: ${day(localDate(ticker.loaded_at))} ${localTime(ticker.loaded_at)}`}</p>
        )}
        {ticker?.price_date && <p>{`${ticker.symbol} latest price: ${day(ticker.price_date)}`}</p>}
      </div>
    </>
  );
}

function SideFigures({figures}: {figures: Schemas['KeyFigures']}) {
  const {change, change_rate: rate} = figures;
  return (
    <>
      <hr />
      <div className="main-figure">
        <Metric
          label="Price"
          value={number(figures.price)}
          delta={change === null ? null : `${signed(change)} (${signedPercent(rate)})`}
        />
      </div>
      <Metrics>
        <Metric label="52-week low" value={number(figures.fifty_two_week_low)} />
        <Metric label="52-week high" value={number(figures.fifty_two_week_high)} />
        <Metric label="Volume" value={big(figures.volume)} />
        <Metric label="Avg volume" value={big(figures.average_volume)} />
      </Metrics>
      <hr />
      <Metrics>
        <Metric label="Market cap" value={big(figures.market_cap)} />
        <Metric label="Dividend yield" value={percentage(figures.dividend_yield_pct)} />
        <Metric label="P/E (trailing)" value={number(figures.trailing_pe)} />
        <Metric label="P/E (forward)" value={number(figures.forward_pe)} />
        <Metric label="EPS (trailing)" value={number(figures.trailing_eps)} />
        <Metric label="Price / book" value={number(figures.price_to_book)} />
        <Metric label="Beta" value={number(figures.beta)} />
      </Metrics>
    </>
  );
}

function Details({
  symbol,
  priceDate,
  details,
}: {
  symbol: string;
  priceDate: string | null;
  details: Schemas['TickerDetails'];
}) {
  const [tab, setTab] = useRemembered('ticker tab', 'Chart');
  const {name, exchange, profile, statistics} = details,
    currency = details.currency ?? '';
  const facts = [
    symbol,
    exchange,
    currency,
    profile.sector,
    profile.industry,
    priceDate && `Prices as of ${day(priceDate)}`,
  ];
  return (
    <div className="stack">
      <h1>{name}</h1>
      <p className="caption">{facts.filter(Boolean).join(' · ')}</p>
      <div className="with-glance">
        <Tabs
          active={tab}
          onChange={setTab}
          tabs={{
            Chart: () => <PriceChart symbol={symbol} />,
            Technical: () => <Technical symbol={symbol} currency={currency} />,
            Profile: () => <Profile profile={profile} statistics={statistics} />,
            Financials: () => <Financials symbol={symbol} />,
            Dividends: () => <Dividends symbol={symbol} />,
            Analysts: () => <Analysts symbol={symbol} />,
            Holders: () => <Holders symbol={symbol} />,
            News: () => <News symbol={symbol} />,
          }}
        />
        <AtAGlance glance={details.glance} currency={currency} />
      </div>
    </div>
  );
}
