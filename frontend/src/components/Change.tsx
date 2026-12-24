import {NOTHING, signedPercent} from '../format';

/** A return, green or red. */
export function Change({rate}: {rate: number | null}) {
  if (rate === null) return NOTHING;
  return <span className={rate >= 0 ? 'green' : 'red'}>{signedPercent(rate)}</span>;
}
