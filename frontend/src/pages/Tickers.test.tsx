import {screen, waitFor, within} from '@testing-library/react';
import {expect, test} from 'vitest';
import {Failure, openApp} from '../testing/app';

/** The followed tickers are in collapsed sections. */
async function openLists(changes = {}) {
  const app = openApp('/stock?symbol=ACME.MC', changes);
  await app.user.click(await screen.findByText(/^My tickers \(/));
  await app.user.click(screen.getByText(/^Observation \(/));
  await screen.findByLabelText('Add a ticker');
  return app;
}

test('tickers owned and under observation are apart, with their change', async () => {
  await openLists();
  expect(screen.getByText('My tickers (1)')).toBeVisible();
  expect(screen.getByText('Observation (2)')).toBeVisible();
  expect(screen.getByRole('button', {name: 'FLAT.MC +10.00%'})).toHaveAttribute('aria-pressed', 'false');
  expect(screen.getByRole('button', {name: 'ACME.MC -2.50%'})).toHaveAttribute('aria-pressed', 'true');
});

test('choosing a ticker shows it', async () => {
  const {user} = await openLists();
  await user.click(screen.getByRole('button', {name: /^FLAT.MC/}));
  expect(await screen.findByText('No data found for "FLAT.MC".')).toBeVisible();
});

test('a new ticker is added in upper case and shown', async () => {
  const {user, requests} = await openLists({'POST /api/watchlist': {symbol: 'FLAT.MC'}});
  await user.type(screen.getByLabelText('Add a ticker'), ' flat.mc {Enter}');
  expect(await screen.findByText('No data found for "FLAT.MC".')).toBeVisible();
  expect(requests).toContainEqual({method: 'POST', address: '/api/watchlist', body: {symbol: 'FLAT.MC'}});
  expect(screen.getByLabelText('Add a ticker')).toHaveValue('');
});

test('nothing is added without a symbol', async () => {
  const {user, requests} = await openLists();
  await user.click(screen.getByRole('button', {name: 'Add to observation'}));
  expect(requests.filter(({method}) => method === 'POST')).toEqual([]);
});

test('an unknown ticker says so and stays in the field, to correct it', async () => {
  const unknown = new Failure(404, {code: 'ticker_not_found', message: 'No data found for "NOPE".'});
  const {user} = await openLists({'POST /api/watchlist': unknown});
  await user.type(screen.getByLabelText('Add a ticker'), 'nope{Enter}');
  expect(await screen.findByRole('alert')).toHaveTextContent('No data found for "NOPE".');
  expect(screen.getByLabelText('Add a ticker')).toHaveValue('nope');
});

test('a ticker without transactions is removed at once', async () => {
  const {user, requests} = await openLists({'DELETE /api/watchlist/ACME.MC': undefined});
  await user.click(screen.getByRole('button', {name: 'Stop following ACME.MC'}));
  await waitFor(() =>
    expect(requests).toContainEqual({
      method: 'DELETE',
      address: '/api/watchlist/ACME.MC?transactions=0',
      body: undefined,
    }),
  );
});

test('removing a ticker with transactions asks first', async () => {
  const {user, requests} = await openLists({'DELETE /api/watchlist/SOLD.MC': undefined});
  await user.click(screen.getByRole('button', {name: 'Stop following SOLD.MC'}));
  const dialog = within(screen.getByRole('alertdialog', {name: 'Stop following SOLD.MC'}));
  expect(dialog.getByText(/delete its 2 transactions\?/)).toBeVisible();
  await user.click(dialog.getByRole('button', {name: 'Cancel'}));
  expect(requests.filter(({method}) => method === 'DELETE')).toEqual([]);

  await user.click(screen.getByRole('button', {name: 'Stop following SOLD.MC'}));
  await user.click(dialog.getByRole('button', {name: 'Delete SOLD.MC'}));
  await waitFor(() => expect(requests.filter(({method}) => method === 'DELETE')).toHaveLength(1));
});

test('if the transactions have changed meanwhile, nothing is removed and the list is asked for again', async () => {
  const changed = new Failure(409, {code: 'transactions_changed', message: 'Nothing was deleted.'});
  const {user, requests} = await openLists({'DELETE /api/watchlist/ACME.MC': changed});
  await user.click(screen.getByRole('button', {name: 'Stop following ACME.MC'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('Nothing was deleted.');
  await waitFor(() =>
    expect(requests.filter(({method, address}) => method === 'GET' && address === '/api/watchlist')).toHaveLength(2),
  );
  expect(screen.getByRole('button', {name: 'Stop following ACME.MC'})).toBeEnabled();
});

test('somebody who follows nothing is welcomed', async () => {
  openApp('/stock', {'GET /api/watchlist': []});
  expect(await screen.findByRole('heading', {name: 'Welcome to StockAnalyst'})).toBeVisible();
});
