import {act, screen, waitFor, within} from '@testing-library/react';
import {expect, test} from 'vitest';
import {Failure, openApp} from '../../testing/app';
import {chart, dividends, portfolio} from '../../testing/data';

async function openTab(name: string, changes = {}) {
  const app = openApp('/', changes);
  await app.user.click(await screen.findByRole('tab', {name}));
  return app;
}

test('the value, its date and the prices it waits for', async () => {
  openApp();
  const line = await screen.findByText(/Values as of 23 Dec 2026/);
  expect(line).toHaveTextContent('1,541.00 EUR');
  expect(line).toHaveTextContent('newer prices are waiting for LATE.MC');
});

test('the holdings are in a table and in a map, and both open the ticker', async () => {
  const {user} = await openTab('Value');
  const row = (await screen.findByRole('cell', {name: /Flat Iberia/})).closest('tr')!;
  expect(
    within(row)
      .getAllByRole('cell')
      .map(cell => cell.textContent),
  ).toEqual([
    'FLAT.MCFlat Iberia',
    '100',
    '8.00 EUR',
    '11.00 EUR',
    '800.00',
    '1,100.00',
    '71.4%',
    '105.00',
    '5',
    '+50.62%',
    '+10.00%',
    '+15.00%',
    'Open',
  ]);
  await user.click(screen.getByRole('button', {name: /^Open FLAT.MC: Flat Iberia, \+10.00%/}));
  expect(await screen.findByText('No data found for "FLAT.MC".')).toBeVisible();
});

test('the map can be coloured by another return', async () => {
  const {user} = await openTab('Value');
  const colours = within(await screen.findByRole('radiogroup', {name: 'Colour by'}));
  await user.click(colours.getByRole('radio', {name: 'Gain'}));
  expect(screen.getByRole('button', {name: /^Open FLAT.MC: Flat Iberia, \+50.62%/})).toBeVisible();
  await user.click(colours.getByRole('radio', {name: 'Day'}));
});

test('another period is asked for', async () => {
  const {user, requests} = await openTab('Value');
  await user.click(await screen.findByRole('radio', {name: '5Y'}));
  await waitFor(() => expect(requests.map(({address}) => address)).toContain('/api/portfolio?period=5y'));
  await user.click(screen.getByRole('radio', {name: '1Y'}));
});

test('without growth and with almost no history', async () => {
  const young = {...portfolio, growth: null, waiting_for: [], chart: {...chart, days: 1}};
  await openTab('Value', {'GET /api/portfolio': young});
  expect(await screen.findByText(/there is almost no history to plot yet/)).toBeVisible();
  expect(screen.queryByText('Annualized growth')).toBeNull();
});

test('everything sold', async () => {
  await openTab('Value', {'GET /api/portfolio': {...portfolio, as_of: null, holdings: [], chart: null}});
  expect(await screen.findByText(/You hold no shares right now/)).toBeVisible();
  expect(screen.getByText('No price history for this period.')).toBeVisible();
});

test('a portfolio without transactions', async () => {
  const {user} = await openTab('Value', {'GET /api/portfolio': null, 'GET /api/transactions': []});
  expect(await screen.findByText(/Your portfolio is empty/)).toBeVisible();
  await user.click(screen.getByRole('tab', {name: 'Transactions'}));
  expect(await screen.findByText('No transactions yet.')).toBeVisible();
  await user.click(screen.getByRole('tab', {name: 'Dividends'}));
  expect(await screen.findByText(/No dividends yet/)).toBeVisible();
});

test('the arrows move between the tabs', async () => {
  const {user} = await openTab('Value');
  await user.keyboard('{ArrowRight}');
  expect(screen.getByRole('tab', {name: 'Transactions'})).toHaveFocus();
  await user.keyboard('{ArrowLeft}{ArrowLeft}');
  expect(screen.getByRole('tab', {name: 'Dividends'})).toHaveAttribute('aria-selected', 'true');
  await user.keyboard('x');
  expect(screen.getByRole('tab', {name: 'Dividends'})).toHaveFocus();
});

test('the history of transactions, where splits cannot be deleted', async () => {
  const {user, requests} = await openTab('Transactions', {'DELETE /api/transactions/2': undefined});
  const split = (await screen.findByRole('cell', {name: 'SPLT.MC'})).closest('tr')!;
  expect(within(split).getByText('+14')).toBeVisible();
  expect(within(split).queryByRole('button', {name: 'Delete'})).toBeNull();
  await user.click(screen.getAllByRole('button', {name: 'Delete'})[0]!);
  await waitFor(() => expect(requests.map(({address}) => address)).toContain('/api/transactions/2'));
});

test('a transaction that a later sale needs is not deleted', async () => {
  const needed = new Failure(409, {code: 'oversold', message: "Can't delete it: a later sale needs these shares."});
  const {user} = await openTab('Transactions', {'DELETE /api/transactions/2': needed});
  await user.click((await screen.findAllByRole('button', {name: 'Delete'}))[0]!);
  expect(await screen.findByRole('alert')).toHaveTextContent('a later sale needs these shares');
});

test.each([
  ['buy', 'Bought 5 TEF.MC on 2026-12-23 at 4.1250.'],
  ['scrip', 'Received 5 TEF.MC as a scrip dividend on 2026-12-23, worth 4.1250 each.'],
])('a %s is recorded and confirmed', async (type, confirmation) => {
  const recorded = {symbol: 'TEF.MC', type, date: '2026-12-23', shares: 5, price: 4.125};
  const {user, requests} = await openTab('Transactions', {'POST /api/transactions': recorded});
  await user.type(await screen.findByLabelText('Ticker'), 'tef.mc');
  await user.selectOptions(screen.getByLabelText('Type'), type);
  await user.type(screen.getByLabelText('Shares'), '5');
  await user.click(screen.getByRole('button', {name: 'Record'}));
  expect(await screen.findByText(confirmation)).toBeVisible();
  expect(requests.find(({method}) => method === 'POST')?.body).toMatchObject({
    symbol: 'TEF.MC',
    type,
    shares: 5,
    price: null, // that day's closing price
  });
  expect(screen.getByLabelText('Ticker')).toHaveValue('');
});

test('without a ticker or a date nothing is sent', async () => {
  const {user, requests} = await openTab('Transactions');
  await user.click(await screen.findByRole('button', {name: 'Record'}));
  expect(screen.getByRole('alert')).toHaveTextContent('Enter a ticker.');
  await user.type(screen.getByLabelText('Ticker'), 'TEF.MC');
  await user.clear(screen.getByLabelText('Date'));
  await user.click(screen.getByRole('button', {name: 'Record'}));
  expect(screen.getByRole('alert')).toHaveTextContent('Enter the date.');
  expect(requests.filter(({method}) => method === 'POST')).toEqual([]);
});

test('a rejected transaction stays in the form', async () => {
  const oversold = new Failure(409, {code: 'oversold', message: 'Selling 50 TEF.MC but only 5 held.'});
  const {user} = await openTab('Transactions', {'POST /api/transactions': oversold});
  await user.type(await screen.findByLabelText('Ticker'), 'TEF.MC');
  await user.click(screen.getByRole('button', {name: 'Record'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('only 5 held');
  expect(screen.getByLabelText('Ticker')).toHaveValue('TEF.MC');
});

test('what is being recorded is not offered again on coming back, but is there if it fails', async () => {
  let fail: (failure: Failure) => void = () => {};
  const waiting = new Promise<Failure>(resolve => (fail = resolve));
  const {user} = await openTab('Transactions', {'POST /api/transactions': () => waiting});
  await user.type(await screen.findByLabelText('Ticker'), 'TEF.MC');
  await user.click(screen.getByRole('button', {name: 'Record'}));
  const visitAnotherPage = async () => {
    await user.click(screen.getByRole('link', {name: 'My profile'}));
    await user.click(screen.getByRole('link', {name: 'My portfolio'}));
  };
  await visitAnotherPage();
  expect(await screen.findByLabelText('Ticker')).toHaveValue('');
  await act(async () => fail(new Failure(409, {code: 'oversold', message: 'Only 5 held.'})));
  await visitAnotherPage();
  expect(await screen.findByLabelText('Ticker')).toHaveValue('TEF.MC');
});

test('the dividends of one ticker', async () => {
  const {user} = await openTab('Dividends');
  const ticker = await screen.findByLabelText('Ticker', {selector: 'select'});
  expect(screen.getByText(/^2 payments: 50.00 EUR collected in cash; 52.50 EUR taken as scrip shares/)).toBeVisible();
  await user.selectOptions(ticker, 'DIVI.MC');
  expect(screen.getByText(/^1 payments: 50.00 EUR collected in cash/)).toBeVisible();
  expect(screen.queryByLabelText('FLAT.MC dividend of 2026-09-15 received as')).toBeNull();
});

test('how a dividend was received can be changed, unless it is a transaction', async () => {
  const {user, requests} = await openTab('Dividends', {'PUT /api/dividends/DIVI.MC/2026-07-27': undefined});
  expect(await screen.findByLabelText('FLAT.MC dividend of 2026-09-15 received as')).toBeDisabled();
  await user.selectOptions(screen.getByLabelText('DIVI.MC dividend of 2026-07-27 received as'), 'scrip');
  await waitFor(() =>
    expect(requests).toContainEqual({
      method: 'PUT',
      address: '/api/dividends/DIVI.MC/2026-07-27',
      body: {kind: 'scrip'},
    }),
  );
});

test('a holding that pays no dividends', async () => {
  await openTab('Dividends', {
    'GET /api/dividends': {...dividends, payments: []},
    'GET /api/dividends/projection': null,
  });
  expect(await screen.findByText(/None of your current holdings paid dividends/)).toBeVisible();
  expect(screen.queryByRole('heading', {name: 'Dividend history'})).toBeNull();
});

test('the expected dividends, by month or year', async () => {
  const {user, requests} = await openTab('Dividends');
  expect(await screen.findByText('Expected to Dec 2027')).toBeVisible();
  await user.click(screen.getByText('Expected payments (2)'));
  expect(await screen.findByRole('cell', {name: '2027-07-27'})).toBeVisible();
  await user.click(screen.getByRole('radio', {name: 'Year'}));
  await waitFor(() =>
    expect(requests.map(({address}) => address)).toContain('/api/dividends/projection?group_by=year'),
  );
});

test('a help icon explains a figure while it has the focus', async () => {
  const {user} = await openTab('Dividends');
  const label = await screen.findByText('Dividends collected', {selector: 'main *'});
  within(label.parentElement!).getByRole('button', {name: 'Help'}).focus();
  expect(await screen.findByRole('tooltip', {hidden: true})).toHaveTextContent(/since your first purchase/);
  await user.keyboard('{Escape}');
  expect(screen.queryByRole('tooltip', {hidden: true})).toBeNull();
});
