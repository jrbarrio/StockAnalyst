import {expect, test} from 'vitest';
import {type Text, type Texts, reasonText} from '.';
import {inLanguage} from '../language';
import {en} from './en';
import {es} from './es';
import cases from './reasons.cases.json';
import type {Reason} from './reasons';

type Tree = {[name: string]: Tree | string | ((...values: never[]) => string)};

/** The texts without values, by their place: {'common.cancel': 'Cancel'}. */
function plainTexts(tree: Tree, place = ''): Record<string, string> {
  return Object.assign(
    {},
    ...Object.entries(tree).map(([name, value]) => {
      if (typeof value === 'string') return {[place + name]: value};
      return typeof value === 'function' ? {} : plainTexts(value, `${place}${name}.`);
    }),
  );
}

const SAME = [
  'words.ticker',
  ...['1mo', '3mo', '6mo'].map(period => `periods.${period}`),
  'transactionTypes.scrip',
  'criteria.dividends.unknown', // empty
  'figures.beta',
  'technical.rsiZones.neutral',
  'company.sector',
  'tickerDividends.splits',
  'valueChart.total',
  'dividends.views.total',
  'dividends.inChart.scrip',
  'dividends.inChart.total',
  'dividends.legend.scrip',
  'history.types.scrip',
  'history.types.split',
];

test('no text was left in English', () => {
  const [english, spanish] = [plainTexts(en), plainTexts(es)];
  expect(Object.keys(spanish)).toEqual(Object.keys(english));
  expect(Object.keys(english).filter(place => english[place] === spanish[place])).toEqual(SAME);
});

const inSpanish = (text: Text) => inLanguage('es', () => text(es as Texts));
const NAMES = /"[^"]*"|`[^`]*`|finance\.yahoo\.com|update_db\.py/g;

test.each(cases)('$reason in Spanish', ({reason, values, text}) => {
  const spanish = inSpanish(reasonText(reason as Reason, values));
  expect(spanish).not.toMatch(/undefined|null|NaN|\[object/);
  if (['not_accepted', 'storage_unavailable'].includes(reason)) return; // those have a detail of the server
  expect(spanish).not.toBe(text);
  expect(spanish.replace(NAMES, '')).not.toMatch(/\b(the|and|is|of|with|your|this|not|file|try)\b/i);
});

test('figures and dates inside a sentence are written in Spanish too', () => {
  const values = {most: 1e9, date: '2000-01-01', symbol: 'A', sold: 1234.5, held: 0.5};
  expect(inSpanish(reasonText('number_too_large', values))).toContain('1.000.000.000');
  expect(inSpanish(reasonText('date_too_early', values))).toContain('1 ene 2000');
  expect(inSpanish(reasonText('oversold', values))).toBe(
    'No tienes tantas acciones: vendes 1234,5 A el 2000-01-01, pero solo tienes 0,5.',
  );
});

test.each([
  ['3', 1, 'Revisa la fila 3: ya está registrada con otro tipo, quizá porque la cambiaste'],
  ['3, 4', 2, 'Revisa las filas 3, 4: ya están registradas con otro tipo, quizá porque las cambiaste'],
])('the notice about the rows %s agrees with their number', (rows, count, start) => {
  expect(es.importing.retyped(rows, count)).toContain(start);
});
