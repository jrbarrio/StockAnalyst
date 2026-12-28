/** Figures and dates as text, in the language of the page. Numbers come out exactly as Python formats them: with toFixed or
 * Intl, some amounts would differ by 0.01. The rounding is the same in every language: only the marks change. */
import {currentLanguage} from './language';

export const NOTHING = '–';
type Value = number | null | undefined;

const inSpanish = () => currentLanguage() === 'es';
const SPACE = '\u00a0'; // it doesn't break a line

export const MILLION = 1e6;

export function decimalMark() {
  return inSpanish() ? ',' : '.';
}

/** Like Python's f'{value:,.{digits}f}', with the marks of the language. */
function fixed(value: number, digits: number, thousands = ',') {
  return marked(inEnglish(value, digits, thousands));
}

/** A figure written in English, with the marks of the language. */
function marked(figure: string) {
  return inSpanish() ? figure.replace(/[.,]/g, mark => (mark === '.' ? ',' : '.')) : figure;
}

/** Exact halves go to the even digit. */
function inEnglish(value: number, digits: number, thousands: string) {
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
  return value == null ? NOTHING : withSign(value * 100, digits);
}

/** A figure that is already a percentage: 4.35 is 4.35%. */
export function percentage(value: Value) {
  return value == null ? NOTHING : withSign(value, 2);
}

function withSign(value: number, digits: number) {
  return inSpanish() ? `${fixed(value, digits)}${SPACE}%` : `${fixed(value, digits, '')}%`;
}

export function signedPercent(value: Value, digits = 2) {
  return value == null ? NOTHING : (isNegative(value) ? '' : '+') + percent(value, digits);
}

/** 4.56B, 1.50M... In Spanish the largest unit is the million, as a billion is another number: 4.560 M. */
export function big(value: Value) {
  if (value == null) return NOTHING;
  if (inSpanish()) {
    const size = Math.abs(value);
    if (size >= MILLION) return `${fixed(value / MILLION, size >= 1000 * MILLION ? 0 : 2)}${SPACE}M`;
    return fixed(value, size >= 1000 ? 0 : 2);
  }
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

/** Every decimal that is stored: 1,234.5. */
export function exact(value: number) {
  const [whole, decimals] = everyDecimal(value).split('.') as [string, string?];
  return marked(whole.replace(/\B(?=(\d{3})+$)/g, ',') + (decimals ? `.${decimals}` : ''));
}

/** The same without separating thousands: as customers write it. */
export function plain(value: number) {
  return marked(everyDecimal(value));
}

/** As few as tell the value from any other: with 8, 100000000.1 would be 100000000.09999999. */
function everyDecimal(value: number) {
  const text = String(value);
  return text.includes('e') ? shortest(inEnglish(value, 8, '')) : text;
}

/** Without the zeros at the end of its decimals. */
function shortest(figure: string) {
  return figure.includes('.') ? figure.replace(/\.?0+$/, '') : figure;
}

/** Up to `significant` digits, without zeros at the end, like Python's f'{value:,.8g}'. */
export function general(value: number, significant = 8) {
  if (value === 0) return isNegative(value) ? '-0' : '0';
  const [, power] = value.toExponential(significant - 1).split('e') as [string, string];
  const exponent = Number(power);
  if (exponent < -4 || exponent >= significant) {
    const digits = shortest(inEnglish(value / 10 ** exponent, significant - 1, ','));
    return `${marked(digits)}e${exponent < 0 ? '-' : '+'}${String(Math.abs(exponent)).padStart(2, '0')}`;
  }
  return marked(shortest(inEnglish(value, significant - 1 - exponent, ',')));
}

export function signedGeneral(value: number) {
  return (isNegative(value) ? '' : '+') + general(value);
}

export const MONTHS = {
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
  es: ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'],
};

function month(date: string) {
  return MONTHS[currentLanguage()][Number(date.slice(5, 7)) - 1];
}

/** '2026-12-24' as 24 Dec 2026. */
export function day(date: string) {
  return `${dayAndMonth(date)} ${date.slice(0, 4)}`;
}

export function dayAndMonth(date: string) {
  return `${date.slice(8, 10)} ${month(date)}`;
}

export function monthAndYear(date: string) {
  return `${month(date)} ${date.slice(0, 4)}`;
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
