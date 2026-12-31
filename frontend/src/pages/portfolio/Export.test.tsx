import {act, screen, waitFor, within} from '@testing-library/react';
import type {UserEvent} from '@testing-library/user-event';
import {expect, test} from 'vitest';
import {discardKeptData, queryClient, sessionQuery} from '../../api/queries';
import {Attachment, Failure, openApp} from '../../testing/app';
import {portfolio, session, transactions} from '../../testing/data';
import {savedFiles} from '../../testing/downloads';

const saved = savedFiles();

const FILE = new Attachment('stockanalyst-2026-12-25.csv', 'Date;Ticker');
const NOTICE = /aren't protected/;
const menuButton = () => screen.findByRole('button', {name: 'Export'});
const list = () => screen.getByRole('group', {name: 'Export'});
const formats = () => within(list()).queryAllByRole('button');
const exportsIn = (requests: {address: string}[]) =>
  requests.map(({address}) => address).filter(address => address.startsWith('/api/export'));

async function choose(user: UserEvent, format: string) {
  await user.click(await menuButton());
  await user.click(within(list()).getByRole('button', {name: new RegExp(`^${format}`)}));
}

async function exportAs(format: 'CSV' | 'Excel' | 'PDF', answer: unknown, changes = {}) {
  const extension = {CSV: 'csv', Excel: 'xlsx', PDF: 'pdf'}[format];
  const app = openApp('/', {[`GET /api/export/${extension}`]: answer, ...changes});
  await choose(app.user, format);
  return app;
}

/** An answer that arrives when the test says so. */
function late() {
  let arrive: (answer: unknown) => void = () => {};
  const answer = new Promise(resolve => (arrive = resolve));
  return {answer, arrive: (value: unknown) => act(async () => arrive(value))};
}

test.each([
  ['CSV', 'csv'],
  ['Excel', 'xlsx'],
  ['PDF', 'pdf'],
] as const)('the %s file is saved with its name', async (format, extension) => {
  const name = `stockanalyst-2026-12-25.${extension}`;
  const {requests} = await exportAs(format, new Attachment(name, 'Date;Ticker'));
  await waitFor(() => expect(saved).toHaveLength(1));
  expect(saved[0]!.name).toBe(name);
  expect(await saved[0]!.content.text()).toBe('Date;Ticker');
  expect(exportsIn(requests)).toEqual([`/api/export/${extension}?language=en`]);
  expect(await menuButton()).toBeEnabled();
  expect(await menuButton()).toHaveFocus();
  expect(screen.queryByRole('alert')).toBeNull();
});

test('the menu says what each file has and that they are not protected, and it is on no other page', async () => {
  const {user} = openApp('/');
  await user.click(await menuButton());
  expect(formats().map(({textContent}) => textContent)).toEqual([
    'CSV Transactions and marked dividends',
    'Excel Overview, holdings and transactions',
    "PDF A report to read. It can't be imported",
  ]);
  expect(list()).toHaveAccessibleDescription(NOTICE);
  await user.keyboard('{Escape}');
  for (const tab of ['Transactions', 'Dividends', 'Value']) {
    await user.click(screen.getByRole('tab', {name: tab}));
    expect(await menuButton()).toBeEnabled();
  }
  for (const page of ['My tickers', 'Alerts']) {
    await user.click(screen.getByRole('link', {name: page}));
    expect(screen.getByRole('link', {name: page})).toHaveAttribute('aria-current', 'page');
    expect(screen.queryByRole('button', {name: 'Export'})).toBeNull();
  }
  await user.click(screen.getByRole('button', {name: /^Account/}));
  await user.click(screen.getByRole('button', {name: 'My profile'}));
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent('My profile');
  expect(screen.queryByRole('button', {name: 'Export'})).toBeNull();
});

test('a second file is not asked for while one is being prepared', async () => {
  const {user, requests} = await exportAs('CSV', new Promise(() => {}));
  const button = screen.getByRole('button', {name: 'Preparing the CSV file…'});
  expect(button).toBeDisabled();
  expect(within(screen.getByRole('banner')).getByRole('status')).toHaveTextContent('Preparing the CSV file…');
  await user.click(button);
  expect(screen.queryByRole('group', {name: 'Export'})).toBeNull();
  expect(exportsIn(requests)).toHaveLength(1);
});

test.each([
  ['files_busy', 503],
  ['exchange_rate_not_loaded', 409],
  ['invalid_input', 422],
  ['internal', 500],
])('%s is said by the bar, on any page, and Export can be pressed again', async (code, status) => {
  const answers = [new Failure(status, {code, message: 'It failed.'}), FILE];
  const {user} = await exportAs('CSV', () => answers.shift());
  expect(await screen.findByRole('alert')).toHaveTextContent('The CSV file was not downloaded. It failed.');
  expect(screen.getByRole('main')).not.toContainElement(screen.getByRole('alert'));
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
  expect(await menuButton()).toHaveFocus();
  expect(saved).toEqual([]);
  await user.click(screen.getByRole('link', {name: 'Alerts'}));
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent('Alerts');
  expect(screen.getByRole('alert')).toBeVisible();

  await user.click(screen.getByRole('link', {name: 'My portfolio'}));
  await choose(user, 'CSV');
  await waitFor(() => expect(saved).toHaveLength(1));
  expect(screen.queryByRole('alert')).toBeNull();
});

test('the message can be closed', async () => {
  const {user} = await exportAs('PDF', new Failure(500, {code: 'internal', message: 'It failed.'}));
  await screen.findByRole('alert');
  await user.click(screen.getByRole('button', {name: 'Close'}));
  expect(screen.queryByRole('alert')).toBeNull();
  expect(screen.getByRole('banner')).toHaveFocus();
});

test('a file and a language that fail have a message each, and closing one leaves the other', async () => {
  const failure = new Failure(500, {code: 'internal', message: 'It failed.'});
  const {user} = await exportAs('Excel', failure, {'PUT /api/session/language': failure});
  await user.click(screen.getByRole('button', {name: 'Language: English'}));
  await user.click(screen.getByRole('button', {name: 'Español'}));
  await waitFor(() => expect(screen.getAllByRole('alert')).toHaveLength(2));
  await user.click(screen.getAllByRole('button', {name: 'Close'})[0]!);
  expect(screen.getByRole('alert')).toHaveTextContent('The language was not changed.');
});

const cut = () => new Response(new ReadableStream({start: stream => stream.error(new TypeError('connection lost'))}));
const noAnswer = () => {
  throw new TypeError('Failed to fetch');
};

test.each([
  ['no answer', noAnswer, 'The app does not answer.', 'Try again'],
  ['a file cut off halfway', cut, 'The app does not answer.', 'Try again'],
  [
    'storage_unavailable',
    new Failure(503, {code: 'storage_unavailable', message: 'No data.'}),
    'No data.',
    'Try again',
  ],
  ['customer_changed', new Failure(409, {code: 'customer_changed', message: 'Another.'}), 'Another.', 'Reload'],
])('%s stops the page, which is the only one to say it', async (_, failure, message, button) => {
  let failing = true;
  const answer = () => (!failing ? FILE : typeof failure === 'function' ? failure() : failure);
  const {user} = await exportAs('CSV', answer);
  expect(await screen.findByRole('alert')).toHaveTextContent(message);
  expect(screen.getByRole('main')).toContainElement(screen.getByRole('alert'));
  expect(screen.queryByRole('button', {name: 'Export'})).toBeNull();
  expect(screen.getByRole('button', {name: 'Language: English'})).toBeEnabled();
  expect(saved).toEqual([]);
  if (button === 'Reload') return void expect(screen.getByRole('button', {name: button})).toBeVisible();

  failing = false;
  await user.click(screen.getByRole('button', {name: button}));
  await choose(user, 'CSV');
  await waitFor(() => expect(saved).toHaveLength(1));
  expect(screen.queryByRole('alert')).toBeNull();
});

test('if the session has ended, the page asks to sign in', async () => {
  let signedIn = true;
  await exportAs(
    'CSV',
    () => {
      signedIn = false;
      return new Failure(401, {code: 'not_signed_in', message: 'Sign in to continue.'});
    },
    {'GET /api/session': () => (signedIn ? session : {...session, customer: null})},
  );
  expect(await screen.findByRole('button', {name: 'Sign in with Google'})).toBeVisible();
  expect(screen.queryByRole('button', {name: 'Export'})).toBeNull();
  expect(screen.queryByRole('alert')).toBeNull();
  expect(saved).toEqual([]);
});

test('a file arrives on another page, and on coming back meanwhile it is still being prepared', async () => {
  const {answer, arrive} = late();
  const {user, requests} = await exportAs('CSV', answer);
  await user.click(screen.getByRole('link', {name: 'Alerts'}));
  await user.click(screen.getByRole('link', {name: 'My portfolio'}));
  expect(await screen.findByRole('button', {name: 'Preparing the CSV file…'})).toBeDisabled();
  await user.click(screen.getByRole('link', {name: 'Alerts'}));
  await arrive(FILE);
  await waitFor(() => expect(saved.map(({name}) => name)).toEqual([FILE.name]));
  expect(screen.queryByRole('alert')).toBeNull();
  await user.click(screen.getByRole('link', {name: 'My portfolio'}));
  expect(await menuButton()).toBeEnabled();
  expect(exportsIn(requests)).toHaveLength(1);
});

test('a file that fails on another page says so there', async () => {
  const {answer, arrive} = late();
  const {user} = await exportAs('Excel', answer);
  await user.click(screen.getByRole('link', {name: 'Alerts'}));
  await arrive(new Failure(503, {code: 'files_busy', message: 'Busy.'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('The Excel file was not downloaded. Busy.');
  expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('Alerts');
});

test('without transactions there is nothing to export, until the first one is recorded', async () => {
  let recorded = false;
  const {user} = openApp('/', {
    'GET /api/portfolio': () => (recorded ? portfolio : null),
    'GET /api/transactions': () => (recorded ? transactions : []),
    'POST /api/transactions': () => {
      recorded = true;
      return {symbol: 'FLAT.MC', type: 'buy', date: '2026-12-23', shares: 3, price: 4};
    },
  });
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  await screen.findByText('No transactions yet.');
  await user.click(await menuButton());
  expect(formats()).toEqual([]);
  expect(list()).toHaveFocus();
  expect(list()).toHaveAccessibleDescription('There is nothing to export yet.');
  await user.keyboard('{Escape}');
  expect(await menuButton()).toHaveFocus();

  await user.type(screen.getByLabelText('Ticker', {selector: 'input'}), 'FLAT.MC');
  await user.type(screen.getByLabelText('Shares'), '3');
  await user.click(screen.getByRole('button', {name: 'Record'}));
  await screen.findByText(/^Transaction history \([1-9]/);
  await user.click(await menuButton());
  await waitFor(() => expect(formats()).toHaveLength(3));
});

test('a portfolio that cannot be valued after having none is offered, as its CSV can be exported', async () => {
  let recorded = false;
  const {user} = openApp('/', {
    'GET /api/portfolio': () =>
      recorded ? new Failure(409, {code: 'exchange_rate_not_loaded', message: 'No rate.'}) : null,
    'GET /api/transactions': () => (recorded ? transactions : []),
    'POST /api/transactions': () => {
      recorded = true;
      return {symbol: 'USCO', type: 'buy', date: '2026-12-23', shares: 3, price: 4};
    },
    'GET /api/export/csv': FILE,
  });
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  await user.type(await screen.findByLabelText('Ticker', {selector: 'input'}), 'USCO');
  await user.type(screen.getByLabelText('Shares'), '3');
  await user.click(screen.getByRole('button', {name: 'Record'}));
  await screen.findByText(/^Transaction history \([1-9]/);
  await waitFor(() => expect(document.querySelector('[aria-busy="false"]')).not.toBeNull());
  await choose(user, 'CSV');
  await waitFor(() => expect(saved).toHaveLength(1));
});

test('before the portfolio has been read, the formats are offered', async () => {
  const {user} = openApp('/', {'GET /api/portfolio': new Promise(() => {})});
  await user.click(await menuButton());
  expect(formats()).toHaveLength(3);
});

test('transactions deleted in another tab: the bar says so and the menu has nothing', async () => {
  let deleted = false;
  const empty = new Failure(422, {code: 'invalid_input', message: 'There are no transactions to export.'});
  const {user} = openApp('/', {
    'GET /api/portfolio': () => (deleted ? null : portfolio),
    'GET /api/transactions': () => (deleted ? [] : transactions),
    'GET /api/export/csv': empty,
  });
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  await screen.findByText(/^Transaction history \([1-9]/);
  deleted = true;
  await choose(user, 'CSV');
  expect(await screen.findByText('No transactions yet.')).toBeVisible();
  expect(screen.getByRole('alert')).toHaveTextContent('There are no transactions to export.');
  await user.click(await menuButton());
  await waitFor(() => expect(list()).toHaveAccessibleDescription('There is nothing to export yet.'));
  expect(formats()).toEqual([]);
});

test('a menu left open when the transactions go says that there is nothing, and Escape closes it', async () => {
  let answer: unknown = portfolio;
  const {user} = openApp('/', {'GET /api/portfolio': () => answer});
  await screen.findByText(/Values as of/);
  await user.click(await menuButton());
  expect(formats()[0]).toHaveFocus();
  answer = null;
  await act(() => discardKeptData());
  await waitFor(() => expect(formats()).toEqual([]));
  expect(list()).toHaveFocus();
  await user.keyboard('{Escape}');
  expect(screen.queryByRole('group', {name: 'Export'})).toBeNull();
});

test('the language changed while a file is prepared changes the bar, and not the file', async () => {
  const {answer, arrive} = late();
  const {user, requests} = await exportAs('CSV', answer, {'PUT /api/session/language': undefined});
  await user.click(screen.getByRole('button', {name: 'Language: English'}));
  await user.click(screen.getByRole('button', {name: 'Español'}));
  expect(await screen.findByRole('button', {name: 'Preparando el archivo CSV…'})).toBeDisabled();
  await arrive(new Failure(500, {code: 'internal', message: 'It failed.'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('No se ha descargado el archivo CSV.');
  expect(exportsIn(requests)).toEqual(['/api/export/csv?language=en']);
});

test.each([
  ['the session has ended', null],
  ['another account has signed in', {...session.customer!, id: 99, display_name: 'Bea'}],
])('a file that arrives when %s is not saved', async (_, customer) => {
  let current: unknown = session;
  const {answer, arrive} = late();
  await exportAs('CSV', answer, {'GET /api/session': () => current});
  current = {...session, customer};
  await act(() => queryClient.invalidateQueries({queryKey: sessionQuery.queryKey}));
  await arrive(FILE);
  await act(() => new Promise(resolve => setTimeout(resolve, 50)));
  expect(saved).toEqual([]);
});

test('once another account has signed in, no other error takes its place, and the file is not saved', async () => {
  const {answer, arrive} = late();
  let current: unknown = session;
  const {user} = await exportAs('CSV', answer, {
    'GET /api/session': () => current,
    'PUT /api/session/language': new Failure(503, {code: 'storage_unavailable', message: 'No data.'}),
  });
  current = new Failure(409, {code: 'customer_changed', message: 'Another account.'});
  await act(() => queryClient.invalidateQueries({queryKey: sessionQuery.queryKey}));
  await waitFor(() => expect(screen.getByRole('button', {name: 'Reload'})).toBeVisible());
  await user.click(screen.getByRole('button', {name: 'Language: English'}));
  await user.click(screen.getByRole('button', {name: 'Español'}));
  await waitFor(() => expect(screen.getByRole('button', {name: 'Language: English'})).toBeVisible());
  expect(screen.getByRole('button', {name: 'Reload'})).toBeVisible();
  await arrive(FILE);
  expect(saved).toEqual([]);
});
