import type {Schemas} from '../../api/client';
import {InSidebar} from '../../components/Layout';
import {Metric, Metrics} from '../../components/Metric';
import {day, dayAndMonth, money, percent, signedMoney, signedPercent} from '../../format';
import {t} from '../../texts';

/** The main figures of the portfolio, in the sidebar: the selected period, the total and the growth. */
export function SideFigures({portfolio}: {portfolio: Schemas['Portfolio']}) {
  const {figures: f, base_currency: currency, as_of: asOf, growth} = portfolio;
  const period = t().periods[portfolio.period];
  const texts = t().portfolio;
  const rate = (value: number | null) => (value === null ? null : signedPercent(value));
  return (
    <InSidebar>
      <hr />
      <div className="main-figure">
        <Metric label={t().words.value} value={money(f.value, currency)} />
      </div>
      <Metrics>
        <Metric
          label={asOf ? texts.dayChangeOf(dayAndMonth(asOf)) : texts.dayChange}
          value={signedMoney(f.day_change, currency)}
          delta={rate(f.day_return)}
          help={texts.dayChangeHelp}
        />
        <Metric
          label={texts.gainIn(period)}
          value={signedMoney(f.period_gain, currency)}
          delta={rate(f.period_return)}
          help={texts.gainInHelp}
        />
        <Metric
          label={texts.dividendsIn(period)}
          value={money(f.period_dividends, currency)}
          help={texts.dividendsInHelp}
        />
      </Metrics>
      <hr />
      <Metrics>
        <Metric
          label={texts.totalGain}
          value={signedMoney(f.total_gain, currency)}
          delta={rate(f.total_return)}
          help={totalGainHelp(f, currency)}
        />
        <Metric label={t().words.netInvested} value={money(f.net_invested, currency)} help={texts.netInvestedHelp} />
        <Metric
          label={t().words.dividendsCollected}
          value={money(f.dividends_collected, currency)}
          help={texts.dividendsCollectedHelp}
        />
        <Metric
          label={t().words.dividendYield}
          value={percent(f.dividend_yield)}
          help={texts.dividendYieldHelp(money(f.dividends_last_year, currency))}
        />
      </Metrics>
      {growth && <Growth growth={growth} />}
    </InSidebar>
  );
}

function totalGainHelp(f: Schemas['PortfolioFigures'], currency: string) {
  return t().portfolio.totalGainHelp(
    money(f.scrip_value, currency),
    signedMoney(f.purchased_gain, currency),
    money(f.dividends_collected, currency),
    Math.abs(f.realized_gain) >= 0.005 ? signedMoney(f.realized_gain, currency) : null,
  );
}

function Growth({growth: g}: {growth: Schemas['Growth']}) {
  const texts = t().portfolio;
  return (
    <>
      <hr />
      <Metrics>
        <Metric
          label={texts.growth}
          value={signedPercent(g.last_12_months)}
          help={g.last_12_months === null ? texts.tooYoung : texts.growthHelp(day(g.year_ago), day(g.as_of))}
        />
        <Metric
          label={texts.annualizedGrowth}
          value={signedPercent(g.annualized)}
          help={texts.annualizedGrowthHelp(day(g.since), g.under_a_year)}
        />
        <Metric
          label={texts.onInvested}
          value={signedPercent(g.last_12_months_on_invested)}
          help={g.last_12_months_on_invested === null ? texts.tooYoung : texts.onInvestedHelp}
        />
        <Metric
          label={texts.annualizedOnInvested}
          value={signedPercent(g.annualized_on_invested)}
          help={texts.annualizedOnInvestedHelp(day(g.since))}
        />
      </Metrics>
    </>
  );
}
