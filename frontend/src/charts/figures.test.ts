/** What the charts are told to draw. How they look is checked in the browser (tests/ui). */
import {expect, test} from 'vitest';
import {setLanguage} from '../language';
import {chart, dividends, indicators, prices, projection, statement} from '../testing/data';
import {NEUTRAL} from '../theme';
import type {Figure} from './Chart';
import {plain, stacked} from './Chart';
import {dividendsByStockFigure, dividendTotalsFigure, projectionFigure, valueFigure} from './portfolio';
import {indicatorsFigure, paymentsFigure, priceFigure, statementFigure, yearlyFigure} from './ticker';

const names = ({traces}: Figure) => traces.map(({name}) => name);

test('the value by stock has the largest one on top, and names from outside are only text', () => {
  const figure = valueFigure(chart, 'stock', 'EUR');
  expect(names(figure).slice(0, 3)).toEqual(['USCO', 'FLAT.MC', 'Total']);
  expect(figure.traces[0]!.hovertemplate).toMatch(/^Dollar &#60;b&#62;Company/);
});

test('the gain is split into what is above and below zero', () => {
  const [above, below] = valueFigure(chart, 'gain', 'EUR').traces;
  expect(above!.y).toEqual([0, 435, 526]);
  expect(below!.y).toEqual([-20, 0, 0]);
});

test('one or two days are drawn as points, with some days around', () => {
  const short = {...chart, dates: chart.dates.slice(0, 1)};
  const {traces, layout} = valueFigure(short, 'gain', 'EUR');
  expect(traces.map(({mode}) => mode)).toEqual(['none', 'none', 'lines+markers']);
  expect(layout!.xaxis).toMatchObject({range: ['2026-12-18', '2026-12-24']});
});

test('each stock is once in the legend of the dividends', () => {
  const {traces} = dividendsByStockFigure(dividends.by_year, 'EUR');
  expect(traces.map(({name, showlegend}) => [name, showlegend])).toEqual([
    ['FLAT.MC', true],
    ['FLAT.MC', false],
    ['DIVI.MC', true],
  ]);
});

test('the yearly totals leave out the kinds of dividend never received', () => {
  const {traces} = dividendTotalsFigure({...dividends.by_year, scrip: [0, 0], total: [105, 0]}, 'EUR');
  expect(traces.map(({name}) => name)).toEqual(['Cash', undefined]);
  expect(traces.at(-1)!.text).toEqual(['105', '']);
});

test.each([
  ['month', 'Jul 2027'],
  ['year', '2027'],
] as const)('the expected dividends by %s', (group, first) => {
  const {traces} = projectionFigure({...projection, group_by: group});
  expect((traces[0]!.x as string[])[0]).toBe(first);
});

test('the prices as candles or as a line, with the chosen averages', () => {
  expect(names(priceFigure(prices, 'candles', [50]))).toEqual(['Price', 'SMA 50', 'Volume']);
  expect(names(priceFigure(prices, 'line', []))).toEqual(['Close', 'Volume']);
});

test('RSI and ADX have axes of their own', () => {
  const axes = Object.fromEntries(indicatorsFigure(indicators).traces.map(({name, yaxis}) => [name, yaxis]));
  expect(axes).toMatchObject({Close: undefined, 'RSI 14': 'y2', 'ADX 14': 'y3'});
});

test('a statement draws its main lines, from the oldest period', () => {
  const figure = statementFigure(statement, 'income_stmt')!;
  expect(names(figure)).toEqual(['Total Revenue']);
  expect(figure.traces[0]).toMatchObject({x: ['2024-12-31', '2025-12-31'], y: [1.9e9, 2e9]});
  expect(statementFigure(statement, 'cashflow')).toBeNull();
});

test('the dividends of a ticker, each one or by year, with the current year in grey', () => {
  expect(paymentsFigure([{date: '2026-10-25', value: 0.22}], '1Y').traces[0]).toMatchObject({y: [0.22]});
  const years = [2025, 2026].map(year => ({year, per_share: 0.2}));
  const [bars] = yearlyFigure(years, 2026).traces;
  expect((bars!.marker as {color: string[]}).color.map(color => color === NEUTRAL)).toEqual([false, true]);
});

test('stacked charts share the height, from top to bottom', () => {
  const {yaxis, yaxis2} = stacked([0.75, 0.25], 0.04) as Record<string, {domain: number[]}>;
  expect(yaxis!.domain[1]).toBe(1);
  expect(yaxis!.domain[0]! - yaxis2!.domain[1]!).toBeCloseTo(0.04);
  expect(yaxis2!.domain[0]).toBeCloseTo(0);
});

test('text from outside cannot be HTML or a template', () => {
  expect(plain('<b>%{y}</b>')).toBe('&#60;b&#62;&#37;&#123;y&#125;&#60;/b&#62;');
});

test('in Spanish, large amounts are drawn in millions and read as on the page', () => {
  setLanguage('es');
  const values = [383_285_000_000, 12_345];
  const figure = statementFigure({periods: ['2025', '2024'], lines: [{name: 'Total Revenue', values}]}, 'income_stmt')!;
  expect(figure.traces[0]).toMatchObject({y: [0.012345, 383_285], customdata: ['12.345', '383.285\u00a0M']});
});
