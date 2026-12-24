/** The charts of the portfolio. */
import type {Schemas} from '../api/client';
import {monthAndYear, number} from '../format';
import * as theme from '../theme';
import {type Figure, plain} from './Chart';

type ValueChart = Schemas['ValueChart'];
export type View = 'Total value' | 'By stock' | 'Gain';

const DAY = 24 * 3600 * 1000;

/** The text of each point: what it is, and its amount. */
function amount(label: string, currency: string) {
  return `${plain(label)}: %{y:,.2f} ${currency}<extra></extra>`;
}

export function valueFigure(chart: ValueChart, view: View, currency: string): Figure {
  const {dates: x} = chart;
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
    line('Value + dividends', chart.with_dividends, {width: 2, color: theme.VALUE_WITH_DIVIDENDS}),
    line('Net invested', chart.net_invested, {width: 1.5, color: theme.NET_INVESTED, dash: 'dash', shape: 'hv'}),
    line('Dividends collected', chart.dividends, {width: 1.5, color: theme.DIVIDENDS, shape: 'hv'}),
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
  const views: Record<View, {title: string; traces: Record<string, unknown>[]}> = {
    'Total value': {
      title: `Value of your stocks (${currency})`,
      traces: [
        {
          ...line('Value of your stocks', chart.total, {width: 2, color: theme.VALUE}, 'Value'),
          fill: 'tozeroy',
          fillcolor: theme.VALUE_AREA,
        },
        ...others,
      ],
    },
    'By stock': {
      title: `Value by stock (${currency})`,
      traces: [
        ...[...chart.stocks].reverse().map(({symbol, name, position, values}) =>
          // the largest one on top
          ({...line(symbol, values, {width: 0.5, color: theme.stockColor(position)}, name), stackgroup: 'holdings'}),
        ),
        line('Total', chart.total, {width: 1.5, color: theme.NEUTRAL, dash: 'dot'}),
        ...others,
      ],
    },
    Gain: {
      title: `Gain: value + dividends - net invested (${currency})`,
      traces: [
        area(
          chart.gain.map(gain => Math.max(gain, 0)),
          theme.GAIN_AREA,
        ),
        area(
          chart.gain.map(gain => Math.min(gain, 0)),
          theme.LOSS_AREA,
        ),
        line('Gain', chart.gain, {width: 2, color: theme.VALUE}),
      ],
    },
  };
  const {title, traces} = views[view];
  const few = x.length < 3;
  return {
    title,
    height: 440,
    traces: few ? traces.map(withPoints) : traces,
    layout: {hovermode: 'x unified', xaxis: few ? aroundDates(x) : {type: 'date'}},
  };
}

/** One or two days can't form a visible line: draw their points too. */
function withPoints(trace: Record<string, unknown>) {
  if (trace.mode === 'none') return trace;
  return {...trace, mode: 'lines+markers', marker: {size: trace.name === 'Net invested' ? 7 : 13}}; // both visible when equal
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
    title: `Dividends received per year (${currency})`,
    height: 380,
    traces: stocks.map(({symbol, name, position, kind, amounts}, index) => ({
      type: 'bar',
      name: symbol,
      legendgroup: symbol,
      x,
      y: amounts,
      showlegend: stocks.findIndex(stock => stock.symbol === symbol) === index,
      marker: {color: theme.stockColor(position), pattern: {shape: HATCHED[kind]}},
      hovertemplate: `${plain(name)} %{x} (${kind}): %{y:,.2f} ${currency}<extra></extra>`,
    })),
    layout: STACKED,
  };
}

export function dividendTotalsFigure(
  {years, cash, scrip, total}: Schemas['YearlyDividends'],
  currency: string,
): Figure {
  const x = years.map(String);
  const forms = [
    {kind: 'cash', name: 'Cash', y: cash, color: theme.DIVIDENDS},
    {kind: 'scrip', name: 'Scrip', y: scrip, color: theme.SCRIP_DIVIDENDS},
  ];
  return {
    title: `Total dividends received per year (${currency})`,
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
      barTotals(x, total, {hovertemplate: `%{x} total: %{y:,.2f} ${currency}<extra></extra>`}),
    ],
    layout: STACKED,
  };
}

export function projectionFigure(projection: Schemas['ProjectedDividends']): Figure {
  const {base_currency: currency, group_by: group, stocks} = projection;
  const x = projection.periods.map(period => (group === 'month' ? monthAndYear(period) : period.slice(0, 4)));
  return {
    title: `Expected dividends per ${group} (${currency})`,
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
