import {useQuery} from '@tanstack/react-query';
import {useMemo} from 'react';
import type {Schemas} from '../../api/client';
import {dividendsQuery} from '../../api/queries';
import {Chart} from '../../charts/Chart';
import {dividendsByStockFigure, dividendTotalsFigure} from '../../charts/portfolio';
import {Choice} from '../../components/Choice';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {Metric, Metrics} from '../../components/Metric';
import {money, percent} from '../../format';
import {useRemembered} from '../../remembered';
import {DividendHistory} from './DividendHistory';
import {FutureDividends} from './FutureDividends';
import {inLanguage, useLanguage} from '../../language';
import {t} from '../../texts';

export function Dividends({hasTransactions}: {hasTransactions: boolean}) {
  if (!hasTransactions) {
    return <Message>{t().dividends.none}</Message>;
  }
  return <Received />;
}

function Received() {
  return (
    <Loaded query={useQuery(dividendsQuery)}>
      {dividends =>
        dividends && (
          <>
            <Figures figures={dividends.figures} currency={dividends.base_currency} />
            {dividends.payments.length > 0 && (
              <>
                <YearlyChart byYear={dividends.by_year} currency={dividends.base_currency} />
                <DividendHistory dividends={dividends} />
              </>
            )}
            <FutureDividends />
            <p className="caption">{t().dividends.about}</p>
          </>
        )
      }
    </Loaded>
  );
}

function Figures({figures, currency}: {figures: Schemas['DividendFigures']; currency: string}) {
  return (
    <Metrics columns={4}>
      <Metric
        label={t().words.dividendsCollected}
        value={money(figures.collected, currency)}
        help={t().dividends.collectedHelp}
      />
      <Metric
        label={t().dividends.lastYear}
        value={money(figures.last_year, currency)}
        help={t().dividends.lastYearHelp}
      />
      <Metric label={t().words.dividendYield} value={percent(figures.dividend_yield)} help={t().dividends.yieldHelp} />
      <Metric
        label={t().dividends.asShares}
        value={money(figures.as_shares, currency)}
        help={t().dividends.asSharesHelp}
      />
    </Metrics>
  );
}

const VIEWS = {stock: dividendsByStockFigure, total: dividendTotalsFigure};
type View = keyof typeof VIEWS;

function YearlyChart({byYear, currency}: {byYear: Schemas['YearlyDividends']; currency: string}) {
  const [view, setView] = useRemembered<View>('dividends chart', 'stock');
  const language = useLanguage();
  const figure = useMemo(
    () => inLanguage(language, () => VIEWS[view](byYear, currency)),
    [language, byYear, currency, view],
  );
  return (
    <>
      <Choice
        label={t().common.show}
        options={Object.keys(VIEWS) as View[]}
        names={t().dividends.views}
        value={view}
        onChange={setView}
      />
      <Chart {...figure} />
      <p className="caption">{t().dividends.captions[view]}</p>
    </>
  );
}
