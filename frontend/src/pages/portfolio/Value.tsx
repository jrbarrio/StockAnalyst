import type {UseQueryResult} from '@tanstack/react-query';
import {useMemo} from 'react';
import {useNavigate} from 'react-router';
import {inLanguage, useLanguage} from '../../language';
import {tickerAddress} from '../../addresses';
import type {Schemas} from '../../api/client';
import {Chart} from '../../charts/Chart';
import {valueFigure, type View} from '../../charts/portfolio';
import {Choice} from '../../components/Choice';
import {HoldingsMap} from '../../components/HoldingsMap';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {type Period, PERIODS} from '../../components/periods';
import {day, money, percent, signedPercent} from '../../format';
import {useRemembered} from '../../remembered';
import {MAP_FALL, MAP_LIMITS, MAP_RISE, MAP_ZERO, returnColor} from '../../theme';
import {HoldingsTable} from './HoldingsTable';
import {t} from '../../texts';

type Portfolio = Schemas['Portfolio'];

interface Props {
  query: UseQueryResult<Portfolio | null>;
  period: Period;
  onPeriodChange: (period: Period) => void;
}

export function Value({query, period, onPeriodChange}: Props) {
  return (
    <>
      <Choice
        label={t().common.period}
        options={PERIODS}
        names={t().periods}
        value={period}
        onChange={onPeriodChange}
      />
      <Loaded query={query}>
        {portfolio => (portfolio ? <CurrentValue portfolio={portfolio} /> : <Message>{t().portfolio.empty}</Message>)}
      </Loaded>
    </>
  );
}

function CurrentValue({portfolio}: {portfolio: Portfolio}) {
  const navigate = useNavigate();
  const open = (symbol: string) => void navigate(tickerAddress(symbol));
  const {holdings, base_currency: currency, period} = portfolio;
  return (
    <>
      {holdings.some(holding => holding.value) && <Map portfolio={portfolio} onOpen={open} />}
      <ValueChart chart={portfolio.chart} currency={currency} />
      {holdings.length ? (
        <HoldingsTable holdings={holdings} currency={currency} period={t().periods[period]} onOpen={open} />
      ) : (
        <Message>{t().portfolio.noShares}</Message>
      )}
      <p className="caption">{t().portfolio.about(currency)}</p>
    </>
  );
}

const COLOR_BY = {day: 'day_return', period: 'period_return', gain: 'total_return'} as const;
type ColorBy = keyof typeof COLOR_BY;

function Map({portfolio, onOpen}: {portfolio: Portfolio; onOpen: (symbol: string) => void}) {
  const [colorBy, setColorBy] = useRemembered<ColorBy>('map colour', 'day');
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
          label={t().map.colourBy}
          options={Object.keys(COLOR_BY) as ColorBy[]}
          names={t().map.colours}
          value={colorBy}
          onChange={setColorBy}
          help={t().map.help(t().periods[portfolio.period])}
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

const VIEWS: View[] = ['total', 'stock', 'gain'];

function ValueChart({chart, currency}: {chart: Schemas['ValueChart'] | null; currency: string}) {
  const [view, setView] = useRemembered<View>('value chart', 'total');
  const language = useLanguage();
  const figure = useMemo(
    () => chart && inLanguage(language, () => valueFigure(chart, view, currency)),
    [language, chart, view, currency],
  );
  const {views, about} = t().valueChart;
  const help = VIEWS.map(name => (
    <p key={name}>
      <strong>{views[name]}</strong>: {about[name]}
    </p>
  ));
  return (
    <>
      <Choice label={t().common.show} options={VIEWS} names={views} value={view} onChange={setView} help={help} />
      {!chart && <Message>{t().valueChart.none}</Message>}
      {chart && chart.days < 3 && <Message>{t().valueChart.short(day(chart.since))}</Message>}
      {figure && <Chart {...figure} />}
    </>
  );
}
