import {keepPreviousData, useQuery} from '@tanstack/react-query';
import {useMemo} from 'react';
import type {Schemas} from '../../api/client';
import {indicatorsQuery, technicalQuery} from '../../api/queries';
import {Chart} from '../../charts/Chart';
import {indicatorsFigure} from '../../charts/ticker';
import {Choice} from '../../components/Choice';
import {Loaded} from '../../components/Loaded';
import {Message} from '../../components/Message';
import {Metric, Metrics} from '../../components/Metric';
import {PERIOD_LABELS, type PeriodLabel, PERIODS} from '../../components/periods';
import {Screen} from '../../components/Screen';
import {capitalize, day, money, NOTHING, number, percent, signedPercent} from '../../format';
import {useRemembered} from '../../remembered';

export function Technical({symbol, currency}: {symbol: string; currency: string}) {
  return (
    <Loaded query={useQuery(technicalQuery(symbol))}>
      {analysis =>
        analysis ? (
          <>
            <Signals signals={analysis.signals} currency={currency} />
            <p>{analysis.summary}</p>
            {analysis.screen && <Screen screen={analysis.screen} />}
            {analysis.key_risk && (
              <p>
                <strong>Key risk:</strong> {analysis.key_risk}
              </p>
            )}
            {analysis.catalyst && (
              <p>
                <strong>Catalyst:</strong> {analysis.catalyst}
              </p>
            )}
            <Indicators symbol={symbol} />
            {analysis.risk && <Risk risk={analysis.risk} />}
            <p className="caption">
              {`Indicators on daily closes up to ${day(analysis.signals.as_of)}, computed with TA-Lib. A reading of past ` +
                'prices, not investment advice.'}
            </p>
          </>
        ) : (
          <Message>No price history to analyse.</Message>
        )
      }
    </Loaded>
  );
}

function Signals({signals: s, currency}: {signals: Schemas['Signals']; currency: string}) {
  const price = (value: number | null) => money(value, currency);
  return (
    <Metrics columns={3}>
      <Metric
        label="Trend"
        value={capitalize(s.trend)}
        help={
          `Price ${price(s.price)} against SMA 50 ${price(s.sma50)} and SMA 200 ${price(s.sma200)}. Bullish: above both; ` +
          'bearish: below them; mixed: in between.'
        }
      />
      <Metric
        label="RSI (14)"
        value={number(s.rsi, 1)}
        delta={capitalize(s.rsi_zone)}
        plain
        help="Relative Strength Index: above 70 overbought, below 30 oversold."
      />
      <Metric
        label="ADX (14)"
        value={number(s.adx, 1)}
        delta={capitalize(s.adx_strength)}
        plain
        help={
          'Average Directional Index, the strength of the trend whatever its direction: 25 or more is a strong trend, ' +
          'under 20 a weak one.'
        }
      />
      <Metric
        label="EMA 12/26"
        value={capitalize(s.ema_signal)}
        plain
        delta={s.ema_cross_days === null ? null : `Crossed ${s.ema_cross_days} trading days ago`}
        help="Short-term momentum: bullish while the 12-day EMA is above the 26-day EMA."
      />
      <Metric
        label="Bollinger (20, 2σ)"
        value={capitalize(s.bb_position)}
        help={`Bands ${price(s.bb_lower)} – ${price(s.bb_upper)}, middle ${price(s.bb_middle)}.`}
      />
      <Metric
        label="Technical target (12M)"
        value={price(s.target)}
        delta={s.target_change === null ? null : signedPercent(s.target_change, 1)}
        help={
          `1-year range ${price(s.year_low)} – ${price(s.year_high)}. Bullish trend: the 1-year high; otherwise the 50% ` +
          'Fibonacci retracement of that range.'
        }
      />
    </Metrics>
  );
}

function Indicators({symbol}: {symbol: string}) {
  const [period, setPeriod] = useRemembered<PeriodLabel>('technical period', '1Y');
  const query = useQuery({...indicatorsQuery(symbol, PERIODS[period]), placeholderData: keepPreviousData});
  return (
    <>
      <Choice label="Period" options={PERIOD_LABELS} value={period} onChange={setPeriod} />
      <Loaded query={query}>
        {indicators => indicators.dates.length > 0 && <IndicatorsChart indicators={indicators} />}
      </Loaded>
    </>
  );
}

function IndicatorsChart({indicators}: {indicators: Schemas['Indicators']}) {
  return <Chart {...useMemo(() => indicatorsFigure(indicators), [indicators])} />;
}

function Risk({risk}: {risk: Schemas['Risk']}) {
  return (
    <>
      <h3>Risk (last 12 months)</h3>
      <Metrics columns={3}>
        <Metric label="Return" value={signedPercent(risk.annual_return, 1)} />
        <Metric
          label="Volatility"
          value={percent(risk.volatility, 1)}
          help="Annualized standard deviation of daily returns"
        />
        <Metric label="Sharpe ratio" value={number(risk.sharpe)} help="Return / volatility (risk-free rate 0)" />
        <Metric
          label="Sortino ratio"
          value={number(risk.sortino)}
          help="Return / annualized volatility of the down days only"
        />
        <Metric label="Max drawdown" value={percent(risk.max_drawdown, 1)} help="Largest fall from a previous high" />
        <Metric
          label="Avg drawdown"
          value={risk.avg_drawdown_days ? `${number(risk.avg_drawdown_days, 0)} days` : NOTHING}
          help="Average length of the periods below a previous high, in trading days"
        />
      </Metrics>
    </>
  );
}
