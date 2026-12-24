import type {ReactNode} from 'react';
import type {Schemas} from '../../api/client';
import {Verdict} from '../../components/Screen';
import {capitalize, day, general, money, NOTHING, number, signedPercent} from '../../format';

/** The answers looked for most often, beside the tabs. */
export function AtAGlance({glance, currency}: {glance: Schemas['AtAGlance']; currency: string}) {
  const {screen, next_dividend: dividend, rsi, trend} = glance;
  return (
    <div className="card glance">
      <dl>
        <dt className="glance-title">At a glance</dt>
        <dd>{screen ? <Verdict verdict={screen.verdict} /> : NOTHING}</dd>
        <Fact label="Timing signals" value={screen ? `${screen.timing_met} of ${screen.timing}` : NOTHING} />
        <Fact label="Fundamentals" value={screen ? `${screen.fundamentals_met} of ${screen.fundamentals}` : NOTHING} />
      </dl>
      <hr />
      <dl>
        <Fact label="Trend" value={trend ? capitalize(trend) : NOTHING} />
        <Fact label="RSI (14)" value={rsi === null ? NOTHING : `${number(rsi, 1)}, ${glance.rsi_zone}`} />
        <Fact label="12-month technical target" value={target(glance, currency)} />
      </dl>
      <hr />
      <dl>
        <Fact
          label={dividend?.estimated ? 'Next dividend (estimated)' : 'Next dividend'}
          value={dividend?.per_share == null ? NOTHING : `${number(dividend.per_share, 4)} ${currency}`}
        />
        <Fact label="Ex-dividend date" value={dividend?.ex_date ? day(dividend.ex_date) : NOTHING} />
      </dl>
      <hr />
      <dl>
        <Fact label="You hold" value={holding(glance, currency)} />
      </dl>
      <p className="caption">
        A mechanical check of your criteria and a reading of past prices, not investment advice.
      </p>
    </div>
  );
}

function Fact({label, value}: {label: string; value: ReactNode}) {
  return (
    <>
      <dt className="caption">{label}</dt>
      <dd>{value}</dd>
    </>
  );
}

function target({target: price, target_change: change}: Schemas['AtAGlance'], currency: string) {
  if (price === null) return NOTHING;
  return `${money(price, currency)}${change === null ? '' : ` (${signedPercent(change, 1)})`}`;
}

function holding({shares, value}: Schemas['AtAGlance'], currency: string) {
  if (!(shares > 0)) return 'No shares';
  return `${general(shares)} shares${value ? `, ${money(value, currency)}` : ''}`;
}
