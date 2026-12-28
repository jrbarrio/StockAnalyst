import type {ReactNode} from 'react';
import type {Schemas} from '../../api/client';
import {Verdict} from '../../components/Screen';
import {day, general, money, NOTHING, number, signedPercent} from '../../format';
import {t} from '../../texts';

/** The answers looked for most often, beside the tabs. */
export function AtAGlance({glance, currency}: {glance: Schemas['AtAGlance']; currency: string}) {
  const {screen, next_dividend: dividend, trend} = glance;
  return (
    <div className="card glance">
      <dl>
        <dt className="glance-title">{t().glance.title}</dt>
        <dd>{screen ? <Verdict verdict={screen.verdict} /> : NOTHING}</dd>
        <Fact label={t().glance.timing} value={screen ? t().glance.met(screen.timing_met, screen.timing) : NOTHING} />
        <Fact
          label={t().glance.fundamentals}
          value={screen ? t().glance.met(screen.fundamentals_met, screen.fundamentals) : NOTHING}
        />
      </dl>
      <hr />
      <dl>
        <Fact label={t().technical.trend} value={trend ? t().technical.trends[trend] : NOTHING} />
        <Fact label="RSI (14)" value={strength(glance)} />
        <Fact label={t().glance.target} value={target(glance, currency)} />
      </dl>
      <hr />
      <dl>
        <Fact
          label={dividend?.estimated ? t().tickerDividends.nextEstimated : t().tickerDividends.next}
          value={dividend?.per_share == null ? NOTHING : `${number(dividend.per_share, 4)} ${currency}`}
        />
        <Fact label={t().words.exDividendDate} value={dividend?.ex_date ? day(dividend.ex_date) : NOTHING} />
      </dl>
      <hr />
      <dl>
        <Fact label={t().glance.youHold} value={holding(glance, currency)} />
      </dl>
      <p className="caption">{t().glance.notAdvice}</p>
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

function strength({rsi, rsi_zone: zone}: Schemas['AtAGlance']) {
  return rsi === null || !zone ? NOTHING : `${number(rsi, 1)}, ${t().technical.rsiZones[zone].toLowerCase()}`;
}

function target({target: price, target_change: change}: Schemas['AtAGlance'], currency: string) {
  if (price === null) return NOTHING;
  return `${money(price, currency)}${change === null ? '' : ` (${signedPercent(change, 1)})`}`;
}

function holding({shares, value}: Schemas['AtAGlance'], currency: string) {
  if (!(shares > 0)) return t().glance.noShares;
  return `${t().glance.shares(general(shares))}${value ? `, ${money(value, currency)}` : ''}`;
}
