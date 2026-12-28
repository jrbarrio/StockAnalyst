import type {Schemas} from '../../api/client';
import {number, percent, signedPercent} from '../../format';
import {t} from '../../texts';

/** The technical analysis in a few sentences. */
export function summary({signals: s, risk}: Schemas['Technical']) {
  const texts = t().technical.summary;
  const hasAverages = s.sma50 !== null && s.sma200 !== null;
  const price = number(s.price);
  return [
    texts.trend[s.trend](hasAverages ? texts.averages(price, number(s.sma50), number(s.sma200)) : price),
    s.adx !== null && texts.adx[s.adx_strength](number(s.adx, 1)),
    s.rsi !== null && texts.rsi[s.rsi_zone](number(s.rsi, 1)),
    texts.momentum(s.ema_signal === 'bullish', s.ema_cross_days),
    s.bb_position && texts.bands[s.bb_position],
    risk &&
      texts.risk(signedPercent(risk.annual_return, 1), percent(risk.volatility, 1), percent(risk.max_drawdown, 1)),
  ]
    .filter(Boolean)
    .join(' ');
}
