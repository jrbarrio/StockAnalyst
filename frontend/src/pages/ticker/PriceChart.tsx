import {keepPreviousData, useQuery} from '@tanstack/react-query';
import {useMemo} from 'react';
import type {Schemas} from '../../api/client';
import {pricesQuery} from '../../api/queries';
import {Chart} from '../../charts/Chart';
import {priceFigure, type PriceStyle} from '../../charts/ticker';
import {Choice} from '../../components/Choice';
import {DataTable} from '../../components/DataTable';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {Metric, Metrics} from '../../components/Metric';
import {inLanguage, useLanguage} from '../../language';
import {type Period, PERIODS} from '../../components/periods';
import {Section} from '../../components/Section';
import {number, signedPercent} from '../../format';
import {useRemembered} from '../../remembered';
import {t} from '../../texts';

const WINDOWS = [20, 50, 200];
const STYLES = ['candles', 'line'] as const;

export function PriceChart({symbol}: {symbol: string}) {
  const [period, setPeriod] = useRemembered<Period>('price period', '1y');
  const [style, setStyle] = useRemembered<PriceStyle>('price style', 'candles');
  const [windows, setWindows] = useRemembered('moving averages', [50, 200]);
  const query = useQuery({...pricesQuery(symbol, period), placeholderData: keepPreviousData});
  return (
    <>
      <Choice label={t().common.period} options={PERIODS} names={t().periods} value={period} onChange={setPeriod} />
      <div className="row">
        <Choice label={t().prices.chart} options={STYLES} names={t().prices.styles} value={style} onChange={setStyle} />
        <Averages chosen={windows} onChange={setWindows} />
      </div>
      <Loaded query={query}>
        {prices =>
          prices ? <Prices prices={prices} style={style} windows={windows} /> : <Message>{t().prices.none}</Message>
        }
      </Loaded>
    </>
  );
}

function Averages({chosen, onChange}: {chosen: number[]; onChange: (windows: number[]) => void}) {
  return (
    <fieldset className="field">
      <legend className="field-label">{t().prices.averages}</legend>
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

function Prices({prices, style, windows}: {prices: Schemas['Prices']; style: PriceStyle; windows: number[]}) {
  const language = useLanguage();
  const figure = useMemo(
    () => inLanguage(language, () => priceFigure(prices, style, windows)),
    [language, prices, style, windows],
  );
  const {summary} = prices;
  return (
    <>
      <Chart {...figure} />
      <Metrics columns={4}>
        <Metric label={t().prices.return} value={signedPercent(summary.change)} />
        <Metric label={t().prices.high} value={number(summary.high)} />
        <Metric label={t().prices.low} value={number(summary.low)} />
        <Metric label={t().prices.lastClose} value={number(summary.last)} help={summary.last_date} />
      </Metrics>
      <Section title={t().prices.table}>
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
  const texts = t().prices;
  const headers = [
    t().words.date,
    texts.open,
    texts.high,
    texts.low,
    texts.close,
    texts.adjustedClose,
    t().words.volume,
  ];
  return <DataTable headers={headers} rows={rows} />;
}
