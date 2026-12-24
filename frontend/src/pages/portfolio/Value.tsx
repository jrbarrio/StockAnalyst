import type {UseQueryResult} from '@tanstack/react-query';
import {useMemo} from 'react';
import {useNavigate} from 'react-router';
import {tickerAddress} from '../../addresses';
import type {Schemas} from '../../api/client';
import {Chart} from '../../charts/Chart';
import {valueFigure, type View} from '../../charts/portfolio';
import {Choice} from '../../components/Choice';
import {HoldingsMap} from '../../components/HoldingsMap';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {PERIOD_LABELS, type PeriodLabel, periodLabel} from '../../components/periods';
import {day, money, percent, signedPercent} from '../../format';
import {useRemembered} from '../../remembered';
import {MAP_FALL, MAP_LIMITS, MAP_RISE, MAP_ZERO, returnColor} from '../../theme';
import {HoldingsTable} from './HoldingsTable';

type Portfolio = Schemas['Portfolio'];

interface Props {
  query: UseQueryResult<Portfolio | null>;
  period: PeriodLabel;
  onPeriodChange: (period: PeriodLabel) => void;
}

export function Value({query, period, onPeriodChange}: Props) {
  return (
    <>
      <Choice label="Period" options={PERIOD_LABELS} value={period} onChange={onPeriodChange} />
      <Loaded query={query}>
        {portfolio =>
          portfolio ? (
            <CurrentValue portfolio={portfolio} />
          ) : (
            <Message>Your portfolio is empty. Record the stocks you have bought in the Transactions tab.</Message>
          )
        }
      </Loaded>
    </>
  );
}

function CurrentValue({portfolio}: {portfolio: Portfolio}) {
  const navigate = useNavigate();
  const open = (symbol: string) => void navigate(tickerAddress(symbol));
  const {holdings, base_currency: currency} = portfolio,
    label = periodLabel(portfolio.period);
  return (
    <>
      {holdings.some(holding => holding.value) && <Map portfolio={portfolio} onOpen={open} />}
      <ValueChart chart={portfolio.chart} currency={currency} />
      {holdings.length ? (
        <HoldingsTable holdings={holdings} currency={currency} period={label} onOpen={open} />
      ) : (
        <Message>You hold no shares right now; the chart shows your earlier holdings.</Message>
      )}
      <p className="caption">
        {`Values in ${currency}; holdings in other currencies are converted at each day's exchange rate. The value uses the ` +
          'shares you held on each day, from your purchases and sales. "Net invested" is what you paid for purchases minus ' +
          'what you received from sales. The gains include the cash dividends collected.'}
      </p>
    </>
  );
}

const COLOR_BY = {Day: 'day_return', Period: 'period_return', Gain: 'total_return'} as const;
type ColorBy = keyof typeof COLOR_BY;

function Map({portfolio, onOpen}: {portfolio: Portfolio; onOpen: (symbol: string) => void}) {
  const [colorBy, setColorBy] = useRemembered<ColorBy>('map colour', 'Day');
  const limit = MAP_LIMITS[colorBy];
  const tiles = portfolio.holdings.flatMap(({symbol, name, value, weight, ...returns}) => {
    if (!value) return [];
    const rate = returns[COLOR_BY[colorBy]];
    return {
      symbol,
      name: name ?? symbol,
      size: value,
      change: signedPercent(rate),
      color: returnColor(rate, limit),
      value: `${money(value, portfolio.base_currency)}, ${percent(weight, 1)}`,
    };
  });
  return (
    <>
      <div className="row">
        <Choice
          label="Colour by"
          options={Object.keys(COLOR_BY) as ColorBy[]}
          value={colorBy}
          onChange={setColorBy}
          help={`The Day, ${periodLabel(portfolio.period)} and Gain columns of the table below`}
        />
        <div className="map-scale">
          {percent(-limit, 0)}
          <i style={{background: `linear-gradient(90deg, ${MAP_FALL}, ${MAP_ZERO}, ${MAP_RISE})`}} />
          {signedPercent(limit, 0)}
        </div>
      </div>
      <HoldingsMap tiles={tiles} onOpen={onOpen} />
    </>
  );
}

const VIEWS: Record<View, string> = {
  'Total value':
    'the combined value of your stocks each day, that value plus the dividends collected so far, the money you ' +
    'have put in, and the dividends collected',
  'By stock': 'the same value split by stock',
  Gain: 'value plus dividends collected minus net invested: what you have earned so far',
};

function ValueChart({chart, currency}: {chart: Schemas['ValueChart'] | null; currency: string}) {
  const [view, setView] = useRemembered<View>('value chart', 'Total value');
  const figure = useMemo(() => chart && valueFigure(chart, view, currency), [chart, view, currency]);
  const help = Object.entries(VIEWS).map(([name, text]) => (
    <p key={name}>
      <strong>{name}</strong>: {text}
    </p>
  ));
  return (
    <>
      <Choice label="Show" options={Object.keys(VIEWS) as View[]} value={view} onChange={setView} help={help} />
      {!chart && <Message>No price history for this period.</Message>}
      {chart && chart.days < 3 && (
        <Message>
          {`Your portfolio starts on ${day(chart.since)} (your first recorded purchase), so there is almost no history to plot ` +
            'yet. If you bought earlier, record your real purchase dates and prices in the Transactions tab.'}
        </Message>
      )}
      {figure && <Chart {...figure} />}
    </>
  );
}
