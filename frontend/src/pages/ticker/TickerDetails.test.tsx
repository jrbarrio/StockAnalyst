import {act, screen, waitFor, within} from '@testing-library/react';
import {expect, test} from 'vitest';
import type {Schemas} from '../../api/client';
import {setLanguage} from '../../language';
import {openApp} from '../../testing/app';
import {technical, ticker, tickerDividends} from '../../testing/data';

const PATH = 'GET /api/tickers/ACME.MC';

async function openTab(name: string, changes = {}) {
  const app = openApp('/stock?symbol=ACME.MC', changes);
  await app.user.click(await screen.findByRole('tab', {name}));
  return app;
}

function valueOf(label: string) {
  return screen.getByText(label, {selector: 'main .metric-label span'}).closest('.metric')!;
}

function tableAfter(heading: string) {
  return within(screen.getByRole('heading', {name: heading}).parentElement!).getByRole('table');
}

test('the figures and the glance beside the tabs', async () => {
  openApp('/stock?symbol=ACME.MC');
  expect(await screen.findByText(/^ACME.MC · Madrid · EUR · Industrials · Tools/)).toBeVisible();
  expect(screen.getByText('+0.50 (+2.50%)')).toBeVisible();
  expect(screen.getByText('25.00 EUR (+22.0%)')).toBeVisible();
  expect(screen.getByText('10 shares, 205.00 EUR')).toBeVisible();
});

test('a ticker of which little is known', async () => {
  const details = ticker.details!;
  const glance: Schemas['AtAGlance'] = {
    screen: null,
    trend: null,
    rsi: null,
    rsi_zone: null,
    target: null,
    target_change: null,
    next_dividend: null,
    shares: 0,
    value: null,
  };
  const figures = {...details.figures, change: null, change_rate: null};
  const unknown = {...ticker, price_date: null, details: {...details, currency: null, figures, glance}};
  openApp('/stock?symbol=ACME.MC', {[PATH]: unknown});
  expect(await screen.findByText('No shares')).toBeVisible();
  const panel = within(screen.getByText('At a glance').closest('.glance') as HTMLElement);
  expect(panel.getAllByText('–')).toHaveLength(8);
});

test('the prices of a period, with the chosen averages', async () => {
  const {user, requests} = await openTab('Chart');
  await waitFor(() => expect(valueOf('Return over period')).toHaveTextContent('+5.13%'));
  const average = screen.getByRole('checkbox', {name: 'SMA 20'});
  await user.click(average);
  expect(average).toBeChecked();
  await user.click(average);
  expect(average).not.toBeChecked();
  await user.click(screen.getByText('Price table'));
  const rows = within(await screen.findByRole('table')).getAllByRole('row');
  expect(rows[1]).toHaveTextContent('2026-12-23'); // the newest first
  await user.click(screen.getByRole('radio', {name: 'Max'}));
  await waitFor(() => expect(requests.map(({address}) => address)).toContain('/api/tickers/ACME.MC/prices?period=max'));
});

test('a period without prices', async () => {
  await openTab('Chart', {[`${PATH}/prices`]: null});
  expect(await screen.findByText('No price history returned for this period.')).toBeVisible();
});

test('the technical analysis', async () => {
  await openTab('Technical');
  expect(await screen.findByText(/^The trend is bullish: the price .* is above both moving averages/)).toBeVisible();
  expect(valueOf('EMA 12/26')).toHaveTextContent('Crossed 12 trading days ago');
  expect(valueOf('Max drawdown')).toHaveTextContent('-12.0%');
  expect(screen.getByText(/RSI is overbought/)).toBeVisible();
});

test('the technical analysis of a recent ticker', async () => {
  const signals = {...technical.signals, ema_cross_days: null, target: null, target_change: null};
  const recent = {...technical, signals, risk: null, key_risk: null, catalyst: null, screen: null};
  await openTab('Technical', {[`${PATH}/technical`]: recent});
  expect(await screen.findByText(/^The trend is bullish: the price .* is above both moving averages/)).toBeVisible();
  expect(valueOf('Technical target (12M)')).toHaveTextContent('–');
  expect(screen.queryByText(/^Risk/)).toBeNull();
});

test('without prices there is no technical analysis', async () => {
  await openTab('Technical', {[`${PATH}/technical`]: null});
  expect(await screen.findByText('No price history to analyse.')).toBeVisible();
});

test('the profile, without what is not known', async () => {
  await openTab('Profile');
  expect(await screen.findByText('Acme makes everything a coyote needs.')).toBeVisible();
  expect(screen.getByRole('link', {name: 'https://acme.example'})).toBeVisible();
  const company = tableAfter('Company');
  expect(company).toHaveTextContent('12,345');
  expect(company).not.toHaveTextContent('City');
});

test('a financial statement, and one without data', async () => {
  const {user} = await openTab('Financials');
  const revenue = (await screen.findByRole('cell', {name: 'Total Revenue'})).closest('tr')!;
  expect(revenue).toHaveTextContent('2.00B1.90B');
  await user.click(screen.getByRole('radio', {name: 'Quarterly'}));
  expect(await screen.findByText('No data returned for this statement.')).toBeVisible();
});

test('the dividends, the next one and the splits', async () => {
  const {user} = await openTab('Dividends');
  await screen.findByText('Annual rate');
  expect(valueOf('Last dividend')).toHaveTextContent('0.2200');
  expect(valueOf('Payment date')).toHaveTextContent('2027-01-23');
  expect(screen.getByRole('cell', {name: '2023-12-20'})).toBeVisible();
  await user.click(screen.getByRole('radio', {name: '1Y'}));
  expect(screen.getByText(/each payment by ex-dividend date \(last 1Y\)/)).toBeVisible();
  await user.click(screen.getByRole('radio', {name: '5Y'}));
  expect(screen.getByText(/Dividends per share by year/)).toBeVisible();
});

test('an estimated dividend, and none in the last year', async () => {
  const estimated = {per_share: 0.2, ex_date: '2027-10-25', pay_date: null, estimated: true};
  const {user} = await openTab('Dividends', {
    [`${PATH}/dividends`]: {...tickerDividends, next_dividend: estimated, last_year: [], splits: []},
  });
  await screen.findByText('Annual rate');
  expect(valueOf('Next dividend (estimated)')).toHaveTextContent('0.2000');
  expect(screen.getByText('No splits recorded.')).toBeVisible();
  await user.click(screen.getByRole('radio', {name: '1Y'}));
  expect(screen.getByText('No dividends in the last 1 year.')).toBeVisible();
});

test('a ticker that has never paid', async () => {
  await openTab('Dividends', {[`${PATH}/dividends`]: {...tickerDividends, payments: [], next_dividend: null}});
  expect(await screen.findByText('No dividend history.')).toBeVisible();
});

test('the opinion of the analysts', async () => {
  await openTab('Analysts');
  await screen.findByText('Consensus');
  expect(valueOf('Consensus')).toHaveTextContent('Strong Buy');
  expect(valueOf('Target (mean)')).toHaveTextContent('+22.0% vs price');
});

test('the consensus stays as Yahoo gives it on a page in Spanish', async () => {
  await openTab('Analysts');
  await screen.findByText('Consensus');
  act(() => setLanguage('es'));
  expect(valueOf('Consenso')).toHaveTextContent('Strong Buy');
});

test('a ticker without analysts', async () => {
  await openTab('Analysts', {[`${PATH}/analysts`]: {consensus: null, opinions: null, targets: null, trends: []}});
  expect(await screen.findByText('No analyst recommendations returned.')).toBeVisible();
  expect(valueOf('Consensus')).toHaveTextContent('–');
});

test('the holders', async () => {
  await openTab('Holders');
  const fund = (await screen.findByRole('cell', {name: 'Fund 0'})).closest('tr')!;
  expect(fund).toHaveTextContent('Fund 02026-09-250.0550,0001,000,000–');
});

test('a ticker without holders', async () => {
  await openTab('Holders', {[`${PATH}/holders`]: {major: [], institutional: []}});
  expect(await screen.findAllByText('Not available.')).toHaveLength(2);
});

test('the news link only to web addresses', async () => {
  await openTab('News');
  expect(await screen.findByRole('link', {name: 'Acme opens a factory'})).toHaveAttribute(
    'href',
    'https://news.example/0',
  );
  expect(screen.getByText('Example Wire · 2026-12-22 07:05')).toBeVisible();
  expect(screen.getByText('A dangerous link')).toBeVisible();
  expect(screen.queryByRole('link', {name: 'A dangerous link'})).toBeNull();
});
