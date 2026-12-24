import {keepPreviousData, useQuery} from '@tanstack/react-query';
import {useMemo} from 'react';
import type {Schemas} from '../../api/client';
import {pricesQuery} from '../../api/queries';
import {Chart} from '../../charts/Chart';
import {priceFigure} from '../../charts/ticker';
import {Choice} from '../../components/Choice';
import {DataTable} from '../../components/DataTable';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {Metric, Metrics} from '../../components/Metric';
import {PERIOD_LABELS, type PeriodLabel, PERIODS} from '../../components/periods';
import {Section} from '../../components/Section';
import {number, signedPercent} from '../../format';
import {useRemembered} from '../../remembered';

const WINDOWS = [20, 50, 200];
const STYLES = ['Candles', 'Line'] as const;

export function PriceChart({symbol}: {symbol: string}) {
  const [period, setPeriod] = useRemembered<PeriodLabel>('price period', '1Y');
  const [style, setStyle] = useRemembered<(typeof STYLES)[number]>('price style', 'Candles');
  const [windows, setWindows] = useRemembered('moving averages', [50, 200]);
  const query = useQuery({...pricesQuery(symbol, PERIODS[period]), placeholderData: keepPreviousData});
  return (
    <>
      <Choice label="Period" options={PERIOD_LABELS} value={period} onChange={setPeriod} />
      <div className="row">
        <Choice label="Chart" options={STYLES} value={style} onChange={setStyle} />
        <Averages chosen={windows} onChange={setWindows} />
      </div>
      <Loaded query={query}>
        {prices =>
          prices ? (
            <Prices prices={prices} style={style} windows={windows} />
          ) : (
            <Message>No price history returned for this period.</Message>
          )
        }
      </Loaded>
    </>
  );
}

function Averages({chosen, onChange}: {chosen: number[]; onChange: (windows: number[]) => void}) {
  return (
    <fieldset className="field">
      <legend className="field-label">Moving averages</legend>
      <div className="tags">
        {WINDOWS.map(window => (
          <label key={window}>
            <input
              type="checkbox"
              checked={chosen.includes(window)}
              onChange={({target}) => onChange(target.checked ? [...chosen, window] : chosen.filter(w => w !== window))}
            />
            <span>SMA {window}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function Prices({prices, style, windows}: {prices: Schemas['Prices']; style: string; windows: number[]}) {
  const figure = useMemo(() => priceFigure(prices, style, windows), [prices, style, windows]);
  const {summary} = prices;
  return (
    <>
      <Chart {...figure} />
      <Metrics columns={4}>
        <Metric label="Return over period" value={signedPercent(summary.change)} />
        <Metric label="High" value={number(summary.high)} />
        <Metric label="Low" value={number(summary.low)} />
        <Metric label="Last close" value={number(summary.last)} help={summary.last_date} />
      </Metrics>
      <Section title="Price table">
        <PriceTable prices={prices} />
      </Section>
    </>
  );
}

function PriceTable({prices}: {prices: Schemas['Prices']}) {
  const {open, high, low, close, adj_close: adjusted, volume} = prices;
  const rows = prices.dates
    .map((date, i) => [
      date,
      ...[open, high, low, close, adjusted].map(values => number(values[i], 4)),
      number(volume[i], 0),
    ])
    .reverse();
  return <DataTable headers={['Date', 'Open', 'High', 'Low', 'Close', 'Adj Close', 'Volume']} rows={rows} />;
}
