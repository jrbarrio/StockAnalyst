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

export function Dividends({hasTransactions}: {hasTransactions: boolean}) {
  if (!hasTransactions) {
    return <Message>No dividends yet. Record the stocks you have bought in the Transactions tab.</Message>;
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
            <p className="caption">
              Dividends are gross (before withholding tax), earned on the shares held the day before each ex-dividend
              date. Only cash dividends count as dividends collected. Scrip dividends count as the shares you received:
              those shares cost nothing, so they are not money invested and lower your average cost.
            </p>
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
        label="Dividends collected"
        value={money(figures.collected, currency)}
        help="Cash dividends earned since your first purchase, gross (before withholding tax)"
      />
      <Metric
        label="Last 12 months"
        value={money(figures.last_year, currency)}
        help="Cash dividends collected in the last 12 months"
      />
      <Metric
        label="Dividend yield"
        value={percent(figures.dividend_yield)}
        help="Cash dividends of the last 12 months relative to the current value"
      />
      <Metric
        label="Received as shares"
        value={money(figures.as_shares, currency)}
        help="Worth of the scrip dividends, received as new shares. Not counted as dividends collected."
      />
    </Metrics>
  );
}

const VIEWS = {
  'By stock': {
    figure: dividendsByStockFigure,
    caption: 'All dividends received: cash (plain bars) and scrip shares (hatched /).',
  },
  Total: {figure: dividendTotalsFigure, caption: 'Yearly totals of all dividends received: cash and scrip shares.'},
};
type View = keyof typeof VIEWS;

function YearlyChart({byYear, currency}: {byYear: Schemas['YearlyDividends']; currency: string}) {
  const [view, setView] = useRemembered<View>('dividends chart', 'By stock');
  const figure = useMemo(() => VIEWS[view].figure(byYear, currency), [byYear, currency, view]);
  return (
    <>
      <Choice label="Show" options={Object.keys(VIEWS) as View[]} value={view} onChange={setView} />
      <Chart {...figure} />
      <p className="caption">
        {VIEWS[view].caption} Only the cash ones count as dividends collected in the figures and the value chart.
      </p>
    </>
  );
}
