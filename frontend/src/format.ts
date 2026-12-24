/** Figures and dates as text. Numbers come out exactly as Python formats them: with toFixed or Intl, some amounts would
 * differ by 0.01. */

export const NOTHING = '–';
type Value = number | null | undefined;

/** Like Python's f'{value:,.{digits}f}': exact halves go to the even digit. */
function fixed(value: number, digits: number, thousands = ',') {
  const exact = decimals(Math.abs(value));
  const cut = exact.indexOf('.') + 1 + digits;
  const kept = BigInt(exact.slice(0, cut).replace('.', ''));
  const rest = exact.slice(cut),
    half = '5'.padEnd(rest.length, '0');
  const rounded = kept + (rest > half || (rest === half && kept % 2n === 1n) ? 1n : 0n);
  const text = rounded.toString().padStart(digits + 1, '0');
  const whole = text.slice(0, text.length - digits).replace(/\B(?=(\d{3})+$)/g, thousands);
  return (isNegative(value) ? '-' : '') + whole + (digits ? `.${text.slice(-digits)}` : '');
}

/** Every decimal a number can have, or more than enough of them. From 1e21 on toFixed gives an exponent instead, but those
 * numbers are whole. */
function decimals(value: number) {
  return value < 1e21 ? value.toFixed(100) : `${BigInt(value)}.${'0'.repeat(100)}`;
}

function isNegative(value: number) {
  return value < 0 || Object.is(value, -0);
}

export function number(value: Value, digits = 2) {
  return value == null ? NOTHING : fixed(value, digits);
}

export function signed(value: Value, digits = 2) {
  return value == null ? NOTHING : (isNegative(value) ? '' : '+') + fixed(value, digits);
}

export function money(value: Value, currency: string | null) {
  return value == null ? NOTHING : `${number(value)} ${currency ?? ''}`.trim();
}

export function signedMoney(value: Value, currency: string) {
  return value == null ? NOTHING : `${signed(value)} ${currency}`;
}

/** A fraction as a percentage: 0.1234 is 12.34%. */
export function percent(value: Value, digits = 2) {
  return value == null ? NOTHING : `${fixed(value * 100, digits, '')}%`;
}

/** A figure that is already a percentage: 4.35 is 4.35%. */
export function percentage(value: Value) {
  return value == null ? NOTHING : `${fixed(value, 2, '')}%`;
}

export function signedPercent(value: Value, digits = 2) {
  return value == null ? NOTHING : (isNegative(value) ? '' : '+') + percent(value, digits);
}

/** 4.56B, 1.50M... */
export function big(value: Value) {
  if (value == null) return NOTHING;
  for (const [size, suffix] of [
    [1e12, 'T'],
    [1e9, 'B'],
    [1e6, 'M'],
    [1e3, 'K'],
  ] as const) {
    if (Math.abs(value) >= size) return fixed(value / size, 2) + suffix;
  }
  return fixed(value, 2);
}

/** Up to `significant` digits, without zeros at the end, like Python's f'{value:,.8g}'. */
export function general(value: number, significant = 8) {
  if (value === 0) return isNegative(value) ? '-0' : '0';
  const [, power] = value.toExponential(significant - 1).split('e') as [string, string];
  const exponent = Number(power);
  if (exponent < -4 || exponent >= significant) {
    const digits = fixed(value / 10 ** exponent, significant - 1).replace(/\.?0+$/, '');
    return `${digits}e${exponent < 0 ? '-' : '+'}${String(Math.abs(exponent)).padStart(2, '0')}`;
  }
  const text = fixed(value, significant - 1 - exponent);
  return text.includes('.') ? text.replace(/\.?0+$/, '') : text;
}

export function signedGeneral(value: number) {
  return (isNegative(value) ? '' : '+') + general(value);
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** '2026-12-24' as 24 Dec 2026. */
export function day(date: string) {
  return `${dayAndMonth(date)} ${date.slice(0, 4)}`;
}

export function dayAndMonth(date: string) {
  return `${date.slice(8, 10)} ${MONTHS[Number(date.slice(5, 7)) - 1]}`;
}

export function monthAndYear(date: string) {
  return `${MONTHS[Number(date.slice(5, 7)) - 1]} ${date.slice(0, 4)}`;
}

/** An instant as a date in the customer's time zone, YYYY-MM-DD. */
export function localDate(instant: string | Date) {
  const when = new Date(instant);
  return [when.getFullYear(), two(when.getMonth() + 1), two(when.getDate())].join('-');
}

export function localTime(instant: string) {
  const when = new Date(instant);
  return `${two(when.getHours())}:${two(when.getMinutes())}`;
}

function two(value: number) {
  return String(value).padStart(2, '0');
}

export function capitalize(text: string) {
  return text.charAt(0).toUpperCase() + text.slice(1).toLowerCase();
}

export function title(text: string) {
  return text.split(/[ _]/).map(capitalize).join(' ');
}

/** '3:1' for a 3-for-1 split, '1:4' for a 1-for-4 reverse split, else the ratio. */
export function splitRatio(ratio: number) {
  if (ratio >= 1) return Number.isInteger(ratio) ? `${ratio}:1` : general(ratio, 6);
  const inverse = 1 / ratio;
  return Math.abs(inverse - Math.round(inverse)) < 1e-6 ? `1:${Math.round(inverse)}` : general(ratio, 6);
}
