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
import {Rich} from '../../components/Rich';
import {t, type Texts} from '../../texts';

export function TickerDetails({symbol}: {symbol: string}) {
  const query = useQuery(tickerQuery(symbol));
  return (
    <>
      <InSidebar>
        {query.data?.details && <SideFigures figures={query.data.details.figures} />}
        <About ticker={query.data} />
      </InSidebar>
      <Loaded query={query} waiting={t().common.loadingTicker(symbol)}>
        {ticker =>
          ticker.details ? (
            <Details key={symbol} symbol={symbol} priceDate={ticker.price_date} details={ticker.details} />
          ) : (
            <Message kind="error">{t().tickers.notFound(symbol)}</Message>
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
          <Rich>{t().tickers.source}</Rich>
        </p>
        {ticker && (
          <p>
            {t().tickers.loadedAt(ticker.symbol, `${day(localDate(ticker.loaded_at))} ${localTime(ticker.loaded_at)}`)}
          </p>
        )}
        {ticker?.price_date && <p>{t().tickers.latestPrice(ticker.symbol, day(ticker.price_date))}</p>}
      </div>
    </>
  );
}

function SideFigures({figures}: {figures: Schemas['KeyFigures']}) {
  const {change, change_rate: rate} = figures;
  const texts = t().figures;
  return (
    <>
      <hr />
      <div className="main-figure">
        <Metric
          label={t().words.price}
          value={number(figures.price)}
          delta={change === null ? null : `${signed(change)} (${signedPercent(rate)})`}
        />
      </div>
      <Metrics>
        <Metric label={texts.yearLow} value={number(figures.fifty_two_week_low)} />
        <Metric label={texts.yearHigh} value={number(figures.fifty_two_week_high)} />
        <Metric label={t().words.volume} value={big(figures.volume)} />
        <Metric label={texts.averageVolume} value={big(figures.average_volume)} />
      </Metrics>
      <hr />
      <Metrics>
        <Metric label={texts.marketCap} value={big(figures.market_cap)} />
        <Metric label={t().words.dividendYield} value={percentage(figures.dividend_yield_pct)} />
        <Metric label={texts.trailingPe} value={number(figures.trailing_pe)} />
        <Metric label={texts.forwardPe} value={number(figures.forward_pe)} />
        <Metric label={texts.trailingEps} value={number(figures.trailing_eps)} />
        <Metric label={texts.priceToBook} value={number(figures.price_to_book)} />
        <Metric label={texts.beta} value={number(figures.beta)} />
      </Metrics>
    </>
  );
}

type Tab = keyof Texts['tickers']['tabs'];

function Details({
  symbol,
  priceDate,
  details,
}: {
  symbol: string;
  priceDate: string | null;
  details: Schemas['TickerDetails'];
}) {
  const [tab, setTab] = useRemembered<Tab>('ticker tab', 'chart');
  const {name, exchange, profile, statistics} = details,
    currency = details.currency ?? '';
  const facts = [
    symbol,
    exchange,
    currency,
    profile.sector,
    profile.industry,
    priceDate && t().tickers.pricesAsOf(day(priceDate)),
  ];
  return (
    <div className="stack">
      <h1>{name}</h1>
      <p className="caption">{facts.filter(Boolean).join(' · ')}</p>
      <div className="with-glance">
        <Tabs
          active={tab}
          onChange={setTab}
          titles={t().tickers.tabs}
          tabs={{
            chart: () => <PriceChart symbol={symbol} />,
            technical: () => <Technical symbol={symbol} currency={currency} />,
            profile: () => <Profile profile={profile} statistics={statistics} />,
            financials: () => <Financials symbol={symbol} />,
            dividends: () => <Dividends symbol={symbol} />,
            analysts: () => <Analysts symbol={symbol} />,
            holders: () => <Holders symbol={symbol} />,
            news: () => <News symbol={symbol} />,
          }}
        />
        <AtAGlance glance={details.glance} currency={currency} />
      </div>
    </div>
  );
}
