/** The charts of the portfolio. */
import type {Schemas} from '../api/client';
import {monthAndYear, number} from '../format';
import * as theme from '../theme';
import {type Figure, plain} from './Chart';
import {t} from '../texts';

type ValueChart = Schemas['ValueChart'];
export type View = 'total' | 'stock' | 'gain';

const DAY = 24 * 3600 * 1000;

/** The text of each point: what it is, and its amount. */
function amount(label: string, currency: string) {
  return `${plain(label)}: %{y:,.2f} ${currency}<extra></extra>`;
}

export function valueFigure(chart: ValueChart, view: View, currency: string): Figure {
  const {dates: x} = chart;
  const {words, valueChart: texts} = t();
  const line = (name: string, y: (number | null)[], style: object, label = name) => ({
    type: 'scatter',
    mode: 'lines',
    name,
    x,
    y,
    line: style,
    hovertemplate: amount(label, currency),
  });
  const others = [
    line(texts.withDividends, chart.with_dividends, {width: 2, color: theme.VALUE_WITH_DIVIDENDS}),
    line(words.netInvested, chart.net_invested, {width: 1.5, color: theme.NET_INVESTED, dash: 'dash', shape: 'hv'}),
    line(words.dividendsCollected, chart.dividends, {width: 1.5, color: theme.DIVIDENDS, shape: 'hv'}),
  ];
  const area = (y: number[], fillcolor: string) => ({
    type: 'scatter',
    mode: 'none',
    x,
    y,
    fill: 'tozeroy',
    fillcolor,
    showlegend: false,
    hoverinfo: 'skip',
  });
  const views: Record<View, Record<string, unknown>[]> = {
    total: [
      {
        ...line(texts.ofStocks, chart.total, {width: 2, color: theme.VALUE}, words.value),
        fill: 'tozeroy',
        fillcolor: theme.VALUE_AREA,
      },
      ...others,
    ],
    stock: [
      ...[...chart.stocks].reverse().map(({symbol, name, position, values}) =>
        // the largest one on top
        ({...line(symbol, values, {width: 0.5, color: theme.stockColor(position)}, name), stackgroup: 'holdings'}),
      ),
      line(texts.total, chart.total, {width: 1.5, color: theme.NEUTRAL, dash: 'dot'}),
      ...others,
    ],
    gain: [
      area(
        chart.gain.map(gain => Math.max(gain, 0)),
        theme.GAIN_AREA,
      ),
      area(
        chart.gain.map(gain => Math.min(gain, 0)),
        theme.LOSS_AREA,
      ),
      line(words.gain, chart.gain, {width: 2, color: theme.VALUE}),
    ],
  };
  const traces = views[view];
  const few = x.length < 3;
  return {
    title: texts.titles[view](currency),
    height: 440,
    traces: few ? traces.map(withPoints) : traces,
    layout: {hovermode: 'x unified', xaxis: few ? aroundDates(x) : {type: 'date'}},
  };
}

/** One or two days can't form a visible line: draw their points too. */
function withPoints(trace: Record<string, unknown>) {
  if (trace.mode === 'none') return trace;
  return {...trace, mode: 'lines+markers', marker: {size: trace.name === t().words.netInvested ? 7 : 13}}; // both visible when equal
}

function aroundDates(dates: string[]) {
  const shifted = (date: string, days: number) => new Date(Date.parse(date) + days * DAY).toISOString().slice(0, 10);
  return {type: 'date', range: [shifted(dates[0]!, -3), shifted(dates.at(-1)!, 3)], tickformat: '%d %b %Y', dtick: DAY};
}

/** Above each bar, its total. */
function barTotals(x: string[], totals: number[], hover: object) {
  return {
    type: 'scatter',
    mode: 'text',
    x,
    y: totals,
    text: totals.map(total => (total ? number(total, 0) : '')),
    textposition: 'top center',
    showlegend: false,
    ...hover,
  };
}

const STACKED = {barmode: 'stack', xaxis: {type: 'category'}};
const HATCHED = {cash: '', scrip: '/'};

/** Scrip dividends are hatched. */
export function dividendsByStockFigure(
  {years, by_stock: stocks}: Schemas['YearlyDividends'],
  currency: string,
): Figure {
  const x = years.map(String);
  return {
    title: t().dividends.perYear(currency),
    height: 380,
    traces: stocks.map(({symbol, name, position, kind, amounts}, index) => ({
      type: 'bar',
      name: symbol,
      legendgroup: symbol,
      x,
      y: amounts,
      showlegend: stocks.findIndex(stock => stock.symbol === symbol) === index,
      marker: {color: theme.stockColor(position), pattern: {shape: HATCHED[kind]}},
      hovertemplate: `${plain(name)} %{x} (${t().dividends.inChart[kind]}): %{y:,.2f} ${currency}<extra></extra>`,
    })),
    layout: STACKED,
  };
}

export function dividendTotalsFigure(
  {years, cash, scrip, total}: Schemas['YearlyDividends'],
  currency: string,
): Figure {
  const x = years.map(String);
  const {inChart, legend} = t().dividends;
  const forms = [
    {kind: inChart.cash, name: legend.cash, y: cash, color: theme.DIVIDENDS},
    {kind: inChart.scrip, name: legend.scrip, y: scrip, color: theme.SCRIP_DIVIDENDS},
  ];
  return {
    title: t().dividends.totalPerYear(currency),
    height: 380,
    traces: [
      ...forms
        .filter(({y}) => y.some(Boolean))
        .map(({kind, name, y, color}) => ({
          type: 'bar',
          name,
          x,
          y,
          marker: {color},
          hovertemplate: `%{x} ${kind}: %{y:,.2f} ${currency}<extra></extra>`,
        })),
      barTotals(x, total, {hovertemplate: `%{x} ${inChart.total}: %{y:,.2f} ${currency}<extra></extra>`}),
    ],
    layout: STACKED,
  };
}

export function projectionFigure(projection: Schemas['ProjectedDividends']): Figure {
  const {base_currency: currency, group_by: group, stocks} = projection;
  const x = projection.periods.map(period => (group === 'month' ? monthAndYear(period) : period.slice(0, 4)));
  return {
    title: t().futureDividends.chart[group](currency),
    height: 380,
    traces: [
      ...stocks.map(({symbol, name, position, amounts}) => ({
        type: 'bar',
        name: symbol,
        x,
        y: amounts,
        marker: {color: theme.stockColor(position)},
        hovertemplate: `${plain(name)} %{x}: %{y:,.2f} ${currency}<extra></extra>`,
      })),
      barTotals(x, projection.per_period, {hoverinfo: 'skip'}),
    ],
    layout: STACKED,
  };
}
