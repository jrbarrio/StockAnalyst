import {screen, waitFor, within} from '@testing-library/react';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';
import {Attachment, Failure, openApp} from '../../testing/app';
import {transactions} from '../../testing/data';

const saved: {name: string; content: Blob}[] = [];

beforeEach(() => {
  saved.length = 0;
  let content: Blob;
  URL.createObjectURL = vi.fn(blob => {
    content = blob as Blob;
    return 'blob:file';
  });
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved.push({name: this.download, content});
  });
});
afterEach(() => vi.restoreAllMocks());

async function exportAs(format: string, answer: unknown) {
  const app = openApp('/', {[`GET /api/export/${format.toLowerCase()}`]: answer});
  await app.user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  const buttons = within(await screen.findByRole('group', {name: 'Export'}));
  await app.user.click(buttons.getByRole('button', {name: format}));
  return app;
}

test('the file is saved with its name', async () => {
  await exportAs('CSV', new Attachment('stockanalyst-2026-12-25.csv', 'Date;Ticker'));
  await waitFor(() => expect(saved).toHaveLength(1));
  expect(saved[0]!.name).toBe('stockanalyst-2026-12-25.csv');
  expect(await saved[0]!.content.text()).toBe('Date;Ticker');
});

test('a second file is not asked for while one is being prepared', async () => {
  const {user, requests} = await exportAs('CSV', new Promise(() => {}));
  const button = screen.getByRole('button', {name: 'CSV'});
  expect(button).toBeDisabled();
  expect(screen.getByText(/Preparing the CSV file/)).toBeVisible();
  await user.click(button);
  expect(requests.filter(({address}) => address.startsWith('/api/export'))).toHaveLength(1);
});

test('a file that cannot be prepared is not saved, and the history is read again', async () => {
  const empty = new Failure(422, {code: 'invalid_input', message: 'There are no transactions to export.'});
  const {requests} = await exportAs('CSV', empty);
  expect(await screen.findByRole('alert')).toHaveTextContent('There are no transactions to export.');
  await waitFor(() => expect(requests.filter(({address}) => address === '/api/transactions')).toHaveLength(2));
  expect(saved).toEqual([]);
});

test('the reason stays when the history turns out to be empty', async () => {
  const empty = new Failure(422, {code: 'invalid_input', message: 'There are no transactions to export.'});
  let asked = 0;
  const {user} = openApp('/', {
    'GET /api/transactions': () => (asked++ ? [] : transactions),
    'GET /api/export/csv': empty,
  });
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  await user.click(await screen.findByRole('button', {name: 'CSV'}));
  expect(await screen.findByText('No transactions yet.')).toBeVisible();
  expect(screen.getByRole('alert')).toHaveTextContent('There are no transactions to export.');
  expect(screen.queryByRole('button', {name: 'CSV'})).toBeNull();
});

test('a file that does not arrive whole is not saved', async () => {
  const cut = new Response(new ReadableStream({start: stream => stream.error(new TypeError('connection lost'))}));
  await exportAs('CSV', cut);
  expect(await screen.findByRole('alert')).toHaveTextContent('The app does not answer.');
  expect(saved).toEqual([]);
});
