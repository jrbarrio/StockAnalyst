/** The charts of a ticker. */
import type {Schemas} from '../api/client';
import * as theme from '../theme';
import {type Figure, stacked} from './Chart';

export const CHARTED_LINES: Record<string, string[]> = {
  income_stmt: ['Total Revenue', 'Gross Profit', 'Operating Income', 'EBITDA', 'Net Income'],
  balance_sheet: [
    'Total Assets',
    'Total Liabilities Net Minority Interest',
    'Stockholders Equity',
    'Total Debt',
    'Cash And Cash Equivalents',
  ],
  cashflow: ['Operating Cash Flow', 'Capital Expenditure', 'Free Cash Flow', 'Cash Dividends Paid'],
};

const RATINGS = {strong_buy: 'Strong buy', buy: 'Buy', hold: 'Hold', sell: 'Sell', strong_sell: 'Strong sell'} as const;
type Rating = keyof typeof RATINGS;

export function priceFigure(prices: Schemas['Prices'], style: string, windows: number[]): Figure {
  const {dates: x, open, high, low, close, volume, averages} = prices;
  const price =
    style === 'Candles'
      ? {
          type: 'candlestick',
          name: 'Price',
          x,
          open,
          high,
          low,
          close,
          increasing: {line: {color: theme.RISE}},
          decreasing: {line: {color: theme.FALL}},
        }
      : {type: 'scatter', mode: 'lines', name: 'Close', x, y: close, line: {color: theme.VALUE}};
  const lines = averages.lines
    .filter(({window}) => windows.includes(window))
    .map(({window, values}) => ({
      type: 'scatter',
      mode: 'lines',
      name: `SMA ${window}`,
      x: averages.dates,
      y: values,
      line: {width: 1.2, color: theme.AVERAGES[`SMA ${window}` as keyof typeof theme.AVERAGES]},
    }));
  const bars = {type: 'bar', name: 'Volume', x, y: volume, yaxis: 'y2', marker: {color: theme.VOLUME}};
  const layout = stacked([0.75, 0.25], 0.03);
  return {
    height: 620,
    traces: [price, ...lines, bars],
    layout: {...layout, xaxis: {...(layout.xaxis as object), rangeslider: {visible: false}}},
  };
}

export function indicatorsFigure(indicators: Schemas['Indicators']): Figure {
  const x = indicators.dates;
  const line = (name: string, y: (number | null)[], color: string, width: number, more = {}) => ({
    type: 'scatter',
    mode: 'lines',
    name,
    x,
    y,
    line: {width, color},
    ...more,
  });
  const threshold = (y: number, yref: string) => ({
    type: 'line',
    xref: 'paper',
    x0: 0,
    x1: 1,
    yref,
    y0: y,
    y1: y,
    line: {dash: 'dot', width: 1, color: theme.NEUTRAL},
  });
  return {
    height: 760,
    traces: [
      line('Bollinger upper', indicators.bb_upper, theme.BAND, 0.8),
      line('Bollinger lower', indicators.bb_lower, theme.BAND, 0.8, {fill: 'tonexty', fillcolor: theme.BAND_AREA}),
      line('Close', indicators.close, theme.VALUE, 1.6),
      line('EMA 12', indicators.ema12, theme.AVERAGES['EMA 12'], 1.1),
      line('EMA 26', indicators.ema26, theme.AVERAGES['EMA 26'], 1.1),
      line('SMA 50', indicators.sma50, theme.AVERAGES['SMA 50'], 1.1),
      line('SMA 200', indicators.sma200, theme.AVERAGES['SMA 200'], 1.1),
      line('RSI 14', indicators.rsi, theme.RSI, 2, {yaxis: 'y2'}),
      line('ADX 14', indicators.adx, theme.ADX, 2, {yaxis: 'y3'}),
    ],
    layout: {
      ...stacked([0.6, 0.2, 0.2], 0.04, [{}, {title: {text: 'RSI'}, range: [0, 100]}, {title: {text: 'ADX'}}]),
      shapes: [threshold(30, 'y2'), threshold(70, 'y2'), threshold(25, 'y3')],
    },
  };
}

export function statementFigure({periods, lines}: Schemas['FinancialStatement'], statement: string): Figure | null {
  const charted = CHARTED_LINES[statement]!.flatMap(name => lines.find(line => line.name === name) ?? []);
  if (!charted.length) return null;
  const x = [...periods].reverse();
  return {
    height: 380,
    traces: charted.map(({name, values}, index) => ({
      type: 'bar',
      name,
      x,
      y: [...values].reverse(),
      marker: {color: theme.HOLDING_COLORS[index]},
    })),
    layout: {barmode: 'group', xaxis: {type: 'category'}},
  };
}

export function paymentsFigure(payments: Schemas['DatedValue'][], range: string): Figure {
  return {
    title: `Dividends per share, each payment by ex-dividend date (last ${range})`,
    height: 360,
    traces: [
      {
        type: 'bar',
        x: payments.map(({date}) => date),
        y: payments.map(({value}) => value),
        marker: {color: theme.DIVIDENDS},
        hovertemplate: '%{x|%d %b %Y}: %{y:.4f}<extra></extra>',
      },
    ],
    layout: {xaxis: {type: 'date'}},
  };
}

/** The current year is usually incomplete: it is grey, so that it isn't read as a cut. */
export function yearlyFigure(years: Schemas['YearlyDividend'][], thisYear: number): Figure {
  return {
    title: 'Dividends per share by year (grey = current year so far)',
    height: 360,
    traces: [
      {
        type: 'bar',
        x: years.map(({year}) => year),
        y: years.map(entry => entry.per_share),
        marker: {color: years.map(({year}) => (year === thisYear ? theme.NEUTRAL : theme.DIVIDENDS))},
        hovertemplate: '%{x}: %{y:.4f}<extra></extra>',
      },
    ],
    layout: years.length <= 20 ? {xaxis: {dtick: 1}} : {},
  };
}

export function ratingsFigure(trends: Schemas['RecommendationTrend'][]): Figure {
  const months = ['This month', '1 month ago', '2 months ago', '3 months ago'];
  const x = trends.map(trend => months[trend.months_ago] ?? trend.period);
  return {
    title: 'Analyst recommendations',
    height: 360,
    traces: Object.entries(RATINGS).map(([rating, name]) => ({
      type: 'bar',
      name,
      x,
      y: trends.map(trend => trend[rating as Rating]),
      marker: {color: theme.RATINGS[rating as Rating]},
    })),
    layout: {barmode: 'stack'},
  };
}
