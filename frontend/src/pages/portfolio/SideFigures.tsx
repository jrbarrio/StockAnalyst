import type {Schemas} from '../../api/client';
import {InSidebar} from '../../components/Layout';
import {Metric, Metrics} from '../../components/Metric';
import {periodLabel} from '../../components/periods';
import {day, dayAndMonth, money, percent, signedMoney, signedPercent} from '../../format';

/** The main figures of the portfolio, in the sidebar: the selected period, the total and the growth. */
export function SideFigures({portfolio}: {portfolio: Schemas['Portfolio']}) {
  const {figures: f, base_currency: currency, as_of: asOf, growth} = portfolio;
  const label = periodLabel(portfolio.period);
  const rate = (value: number | null) => (value === null ? null : signedPercent(value));
  return (
    <InSidebar>
      <hr />
      <div className="main-figure">
        <Metric label="Value" value={money(f.value, currency)} />
      </div>
      <Metrics>
        <Metric
          label={asOf ? `Day change (${dayAndMonth(asOf)})` : 'Day change'}
          value={signedMoney(f.day_change, currency)}
          delta={rate(f.day_return)}
          help="Change on the valuation date against the previous trading day"
        />
        <Metric
          label={`Gain (${label})`}
          value={signedMoney(f.period_gain, currency)}
          delta={rate(f.period_return)}
          help="Change in value plus dividends collected, not counting purchases and sales in the period"
        />
        <Metric
          label={`Dividends (${label})`}
          value={money(f.period_dividends, currency)}
          help="Cash dividends collected in the selected period"
        />
      </Metrics>
      <hr />
      <Metrics>
        <Metric
          label="Total gain"
          value={signedMoney(f.total_gain, currency)}
          delta={rate(f.total_return)}
          help={totalGainHelp(f, currency)}
        />
        <Metric label="Net invested" value={money(f.net_invested, currency)} help="Purchases minus sales" />
        <Metric
          label="Dividends collected"
          value={money(f.dividends_collected, currency)}
          help={
            'Cash dividends earned since your first purchase, gross (before withholding tax). Scrip dividends count as ' +
            'shares instead.'
          }
        />
        <Metric
          label="Dividend yield"
          value={percent(f.dividend_yield)}
          help={`Cash dividends of the last 12 months (${money(f.dividends_last_year, currency)}) relative to the value`}
        />
      </Metrics>
      {growth && <Growth growth={growth} />}
    </InSidebar>
  );
}

function totalGainHelp(f: Schemas['PortfolioFigures'], currency: string) {
  const sold =
    Math.abs(f.realized_gain) >= 0.005 ? ` plus gains on shares sold (${signedMoney(f.realized_gain, currency)})` : '';
  return (
    `Current value of your scrip shares (${money(f.scrip_value, currency)}) plus current value minus purchase value of ` +
    `your purchased shares (${signedMoney(f.purchased_gain, currency)}) plus cash dividends collected ` +
    `(${money(f.dividends_collected, currency)})${sold}, since your first purchase.`
  );
}

const METHOD =
  'Money-weighted return (XIRR): purchases and sales count as money put in and taken out on their dates, so ' +
  'they are not growth; cash dividends count as money received.';
const ON_INVESTED =
  'Gain (value plus cash dividends minus net invested) relative to the net invested (purchases minus sales).';
const TOO_YOUNG = 'The portfolio is less than 12 months old.';

function Growth({growth: g}: {growth: Schemas['Growth']}) {
  const extreme = g.under_a_year ? ' That is less than a year ago, so the annualized rate can look extreme.' : '';
  return (
    <>
      <hr />
      <Metrics>
        <Metric
          label="Growth (last 12 months)"
          value={signedPercent(g.last_12_months)}
          help={
            g.last_12_months === null ? TOO_YOUNG : `${METHOD} From the value on ${day(g.year_ago)} to ${day(g.as_of)}.`
          }
        />
        <Metric
          label="Annualized growth"
          value={signedPercent(g.annualized)}
          help={`${METHOD} Per year since your first purchase on ${day(g.since)}.${extreme}`}
        />
        <Metric
          label="Gain on invested (last 12 months)"
          value={signedPercent(g.last_12_months_on_invested)}
          help={
            g.last_12_months_on_invested === null
              ? TOO_YOUNG
              : `${ON_INVESTED} The gain of the last 12 months divided by the net invested a year ago; money added during the ` +
                'year is not in the base.'
          }
        />
        <Metric
          label="Annualized gain on invested"
          value={signedPercent(g.annualized_on_invested)}
          help={
            `${ON_INVESTED} The total gain spread evenly over the years since your first purchase on ${day(g.since)}, as ` +
            'if all the money had been invested that day.'
          }
        />
      </Metrics>
    </>
  );
}
