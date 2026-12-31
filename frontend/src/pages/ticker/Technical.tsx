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
import {inLanguage, useLanguage} from '../../language';
import {type Period, PERIODS} from '../../components/periods';
import {Screen} from '../../components/Screen';
import {day, money, NOTHING, number, percent, signedPercent} from '../../format';
import {useRemembered} from '../../remembered';
import {t} from '../../texts';
import {summary} from './summary';

export function Technical({symbol, currency}: {symbol: string; currency: string}) {
  return (
    <Loaded query={useQuery(technicalQuery(symbol))}>
      {analysis =>
        analysis ? (
          <>
            <Signals signals={analysis.signals} currency={currency} />
            <p>{summary(analysis)}</p>
            {analysis.screen && <Screen screen={analysis.screen} />}
            {analysis.key_risk && (
              <p>
                <strong>{t().technical.keyRisk}</strong>{' '}
                {t().technical.risks[analysis.key_risk](analysis.signals.ma_cross_days ?? 0)}
              </p>
            )}
            {analysis.catalyst && (
              <p>
                <strong>{t().technical.catalyst}</strong>{' '}
                {t().technical.catalysts[analysis.catalyst](
                  number(analysis.signals.sma50),
                  analysis.signals.ma_cross_days ?? 0,
                )}
              </p>
            )}
            <Indicators symbol={symbol} />
            {analysis.risk && <Risk risk={analysis.risk} />}
            <p className="caption">{t().technical.asOf(day(analysis.signals.as_of))}</p>
          </>
        ) : (
          <Message>{t().technical.none}</Message>
        )
      }
    </Loaded>
  );
}

function Signals({signals: s, currency}: {signals: Schemas['Signals']; currency: string}) {
  const price = (value: number | null) => money(value, currency);
  const texts = t().technical;
  return (
    <Metrics columns={3}>
      <Metric
        label={texts.trend}
        value={texts.trends[s.trend]}
        help={texts.trendHelp(price(s.price), price(s.sma50), price(s.sma200))}
      />
      <Metric label="RSI (14)" value={number(s.rsi, 1)} delta={texts.rsiZones[s.rsi_zone]} plain help={texts.rsiHelp} />
      <Metric
        label="ADX (14)"
        value={number(s.adx, 1)}
        delta={texts.adxStrengths[s.adx_strength]}
        plain
        help={texts.adxHelp}
      />
      <Metric
        label="EMA 12/26"
        value={texts.trends[s.ema_signal]}
        plain
        delta={s.ema_cross_days === null ? null : texts.crossed(s.ema_cross_days)}
        help={texts.emaHelp}
      />
      <Metric
        label="Bollinger (20, 2σ)"
        value={s.bb_position ? texts.bandPositions[s.bb_position] : texts.unknownBands}
        help={texts.bandsHelp(price(s.bb_lower), price(s.bb_upper), price(s.bb_middle))}
      />
      <Metric
        label={texts.target}
        value={price(s.target)}
        delta={s.target_change === null ? null : signedPercent(s.target_change, 1)}
        help={texts.targetHelp(price(s.year_low), price(s.year_high))}
      />
    </Metrics>
  );
}

function Indicators({symbol}: {symbol: string}) {
  const [period, setPeriod] = useRemembered<Period>('technical period', '1y');
  const query = useQuery({...indicatorsQuery(symbol, period), placeholderData: keepPreviousData});
  return (
    <>
      <Choice label={t().common.period} options={PERIODS} names={t().periods} value={period} onChange={setPeriod} />
      <Loaded query={query}>
        {indicators => indicators.dates.length > 0 && <IndicatorsChart indicators={indicators} />}
      </Loaded>
    </>
  );
}

function IndicatorsChart({indicators}: {indicators: Schemas['Indicators']}) {
  const language = useLanguage();
  return <Chart {...useMemo(() => inLanguage(language, () => indicatorsFigure(indicators)), [language, indicators])} />;
}

function Risk({risk}: {risk: Schemas['Risk']}) {
  const texts = t().technical;
  return (
    <>
      <h3>{texts.risk}</h3>
      <Metrics columns={3}>
        <Metric label={texts.return} value={signedPercent(risk.annual_return, 1)} />
        <Metric label={texts.volatility} value={percent(risk.volatility, 1)} help={texts.volatilityHelp} />
        <Metric label={texts.sharpe} value={number(risk.sharpe)} help={texts.sharpeHelp} />
        <Metric label={texts.sortino} value={number(risk.sortino)} help={texts.sortinoHelp} />
        <Metric label={texts.maxDrawdown} value={percent(risk.max_drawdown, 1)} help={texts.maxDrawdownHelp} />
        <Metric
          label={texts.averageDrawdown}
          value={risk.avg_drawdown_days ? texts.days(number(risk.avg_drawdown_days, 0)) : NOTHING}
          help={texts.averageDrawdownHelp}
        />
      </Metrics>
    </>
  );
}
