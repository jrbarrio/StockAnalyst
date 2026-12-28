import {act, screen, waitFor, within} from '@testing-library/react';
import {expect, test} from 'vitest';
import type {Schemas} from '../../api/client';
import {queryClient, sessionQuery} from '../../api/queries';
import {Failure, openApp} from '../../testing/app';
import {session} from '../../testing/data';

type Preview = Schemas['ImportPreview'];

const CHECK = 'POST /api/imports/check';
const TICKERS = 'POST /api/imports/tickers';
const IMPORT = 'POST /api/imports';
const FILE = new File(['Date;Ticker\n2026-01-05;FLAT.MC'], 'mine.csv');
const LIMIT = failure(502, 'market_data_unavailable', 'Wait some minutes and try again.');
const UNKNOWN = failure(404, 'ticker_not_found', 'No data found.');

const purchase: Schemas['FileTransaction'] = {
  row: 2,
  symbol: 'FLAT.MC',
  type: 'buy',
  date: '2026-01-05',
  shares: 10,
  price: 8.5,
  currency: 'EUR',
  at_close: false,
  far_close: null,
  recorded_as: null,
  like_split: null,
};
const dividend: Schemas['FileDividend'] = {
  row: 3,
  symbol: 'FLAT.MC',
  ex_date: '2026-06-01',
  kind: 'cash',
  has_dividend: true,
};
const nothing: Preview = {
  agreed: null,
  problems: [],
  missing: [],
  added: [],
  skipped: [],
  dividends_added: [],
  dividends_skipped: [],
  dividends_kept: [],
  unused_columns: [],
  missing_rates: [],
};
const ready: Preview = {
  ...nothing,
  agreed: 'one',
  added: [purchase],
  dividends_added: [dividend, {...dividend, row: 4}],
};

function failure(status: number, code: string, message = 'Some message.') {
  return new Failure(status, {code, message});
}

function missing(...symbols: string[]): Preview {
  return {...nothing, missing: symbols.map((symbol, index) => ({symbol, rows: [index + 2]}))};
}

/** Each time, the next answer; then the last one again. */
function inTurn(...answers: unknown[]) {
  return () => (answers.length > 1 ? answers.shift() : answers[0]);
}

/** An answer that arrives when the test says so. */
function later() {
  let arrive: (answer: unknown) => void = () => {};
  const answer = new Promise(resolve => (arrive = resolve));
  return {answer, arrive};
}

async function openImport(answers: Record<string, unknown>) {
  const app = openApp('/', answers);
  await app.user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  await app.user.click(await screen.findByRole('button', {name: 'Import'}));
  const sent = (address: string) => app.requests.filter(request => request.address.split('?')[0] === address);
  return {...app, sent};
}

async function importFile(answers: Record<string, unknown>, file = FILE) {
  const app = await openImport(answers);
  await app.user.upload(screen.getByLabelText('Choose a file'), file);
  return app;
}

const panel = () => within(screen.getByRole('region', {name: 'Import transactions'}));
const button = (name: string | RegExp) => panel().findByRole('button', {name});
const noButton = (name: string | RegExp) => expect(panel().queryByRole('button', {name})).toBeNull();

// --- Checking and confirming -----------------------------------------------------

test('a file is checked, shown and added', async () => {
  const {user, requests, sent} = await importFile({[CHECK]: ready, [IMPORT]: {transactions: 1, dividends: 2}});
  const added = within(await screen.findByRole('table', {name: 'To add (1)'}));
  expect(added.getAllByRole('cell').map(cell => cell.textContent)).toEqual([
    '2',
    '2026-01-05',
    'FLAT.MC',
    'Buy',
    '10',
    '8.5000 EUR',
  ]);
  expect(sent('/api/imports')).toEqual([]);
  const histories = sent('/api/transactions').length;

  await user.click(await button('Add 1 transaction and 2 choices'));
  expect(await panel().findByText('Added 1 transaction and 2 choices.')).toBeVisible();
  const [request] = sent('/api/imports');
  expect(request!.address).toBe('/api/imports?agreed=one');
  expect(await (request!.body as Blob).text()).toBe(await FILE.text());
  await waitFor(() => expect(sent('/api/transactions').length).toBeGreaterThan(histories));
  expect(requests.filter(({address}) => address.includes('mine.csv'))).toEqual([]);

  await user.click(await button('Close'));
  expect(screen.queryByRole('region', {name: 'Import transactions'})).toBeNull();
  expect(screen.getByRole('button', {name: 'Import'})).toHaveFocus();
});

test('everything that the customer should know is shown', async () => {
  const preview: Preview = {
    ...ready,
    added: [{...purchase, at_close: true}],
    skipped: [{...purchase, row: 9}],
    dividends_added: [{...dividend, has_dividend: false}],
    dividends_kept: [{...dividend, row: 5}],
    dividends_skipped: [{...dividend, row: 6}],
    unused_columns: ['Broker', '<b>x</b>'],
    missing_rates: ['CHFEUR=X'],
  };
  await importFile({[CHECK]: preview});
  expect(await screen.findByRole('table', {name: 'To add (1)'})).toHaveTextContent("8.5000 EUR (day's close)");
  expect(screen.getByRole('table', {name: 'Already recorded, and skipped (1)'})).toHaveTextContent('9');
  expect(screen.getByRole('table', {name: 'Dividend choices to add (1)'})).toHaveTextContent('it changes nothing');
  expect(screen.getByRole('table', {name: /which stay as they are/})).toHaveTextContent('FLAT.MC');
  expect(screen.getByRole('table', {name: /choices already recorded/})).toHaveTextContent('6');
  expect(panel().getByText('These columns are not used: Broker, <b>x</b>.')).toBeVisible();
  expect(panel().getByText('make load TICKERS="CHFEUR=X"')).toBeVisible();
});

test('a price far from the close of its day is told', async () => {
  const added = [
    {...purchase, price: 1727, far_close: 1.72},
    {...purchase, row: 3, price: 0.00001234},
  ];
  await importFile({[CHECK]: {...ready, added}});
  expect(await panel().findByText(/^Check the price in row 2: it is very far/)).toBeVisible();
  const table = screen.getByRole('table', {name: 'To add (2)'});
  expect(table).toHaveTextContent('1,727.0000 EUR (that day it closed at 1.7200)');
  expect(table).toHaveTextContent('0.00001234 EUR');
});

test('the exchange rate of a stored ticker is downloaded, and without it the file can be imported', async () => {
  const lacking = {...ready, missing_rates: ['CADEUR=X']};
  const {sent} = await importFile({[CHECK]: lacking, [TICKERS]: LIMIT});
  expect(await button(/^Add 1 transaction/)).toBeEnabled();
  expect(panel().getByText(/An exchange rate could not be downloaded/)).toBeVisible();
  expect(sent('/api/imports/tickers').map(({body}) => body)).toEqual([{symbol: 'CADEUR=X'}]);
});

test('with wrong rows no rate is downloaded, nor told as failed', async () => {
  const problems = [{sheet: null, row: 4, reason: 'date_missing', values: {}}];
  const {sent} = await importFile({[CHECK]: {...nothing, problems, missing_rates: ['CADEUR=X']}});
  expect(await panel().findByText('The date is missing.')).toBeVisible();
  expect(panel().queryByText(/exchange rate/)).toBeNull();
  expect(sent('/api/imports/tickers')).toEqual([]);
});

test('an outage while downloading a rate is not taken for a missing rate', async () => {
  const lacking = {...ready, missing_rates: ['CADEUR=X']};
  const outage = failure(503, 'storage_unavailable', 'No database.');
  await importFile({[CHECK]: lacking, [TICKERS]: outage});
  expect(await screen.findByText('No database.')).toBeVisible();
  expect(screen.queryByRole('button', {name: /^Add/})).toBeNull();
});

test('the file is forgotten when the session becomes that of another customer', async () => {
  const {user} = await importFile({[CHECK]: ready});
  await button(/^Add/);
  act(() => queryClient.setQueryData(sessionQuery.queryKey, {...session, customer: {...session.customer!, id: 99}}));
  await waitFor(() => expect(screen.queryByRole('region', {name: 'Import transactions'})).toBeNull());
  await user.click(screen.getByRole('button', {name: 'Import'}));
  expect(screen.queryByText('mine.csv')).toBeNull();
});

test('a file with nothing new cannot be added', async () => {
  await importFile({[CHECK]: {...nothing, skipped: [purchase]}});
  expect(await panel().findByText(/there is nothing to add/)).toBeVisible();
  noButton(/^Add/);
});

test('wrong rows are shown, and the corrected file can be chosen', async () => {
  const problems: Preview['problems'] = [
    {sheet: null, row: 4, reason: 'date_missing', values: {}},
    {sheet: 'Dividends', row: 7, reason: 'not_a_number', values: {written: 'ten', column: 'Price'}},
    {sheet: null, row: null, reason: 'without_transactions', values: {symbol: 'ACME.MC'}},
  ];
  const {user, sent} = await importFile({[CHECK]: inTurn({...missing('NEW.MC'), problems}, ready)});
  const wrong = within(await screen.findByRole('table', {name: 'What is wrong (3)'}));
  expect(wrong.getAllByRole('cell').map(cell => cell.textContent)).toEqual([
    'Row 4',
    'The date is missing.',
    'Dividends, row 7',
    'Price: "ten" is not a number.',
    '–',
    'There are no transactions of ACME.MC, in the file or recorded.',
  ]);
  expect(panel().getByText(/also has 1 ticker whose data/)).toBeVisible();
  expect(sent('/api/imports/tickers')).toEqual([]); // not before the file is right
  noButton(/^Add/);
  await user.upload(panel().getByLabelText('Choose another file'), FILE);
  expect(await button(/^Add/)).toBeEnabled();
});

test('long lists are shown in part', async () => {
  const added = Array.from({length: 25}, (_, index) => ({...purchase, row: index + 2}));
  const {user} = await importFile({[CHECK]: {...ready, added}});
  const table = await screen.findByRole('table', {name: 'To add (25)'});
  expect(within(table).getAllByRole('row')).toHaveLength(21);
  await user.click(await button('Show the other 5'));
  expect(within(table).getAllByRole('row')).toHaveLength(26);
});

// --- Files that are rejected -----------------------------------------------------

test('a rejected file offers only to choose another', async () => {
  const rejected = failure(422, 'file_rejected', "A PDF can't be imported.");
  const {user} = await importFile({[CHECK]: inTurn(rejected, ready)});
  expect(await screen.findByRole('alert')).toHaveTextContent("A PDF can't be imported.");
  noButton(/again/i);
  await user.upload(panel().getByLabelText('Choose a file'), FILE);
  expect(await button(/^Add/)).toBeEnabled();
  expect(screen.queryByRole('alert')).toBeNull();
});

test('a file over the limit is not sent', async () => {
  const {sent} = await importFile({[CHECK]: ready}, new File([new Uint8Array(5 * 1024 * 1024 + 1)], 'large.csv'));
  expect(await screen.findByRole('alert')).toHaveTextContent('larger than 5 MB. Divide it');
  expect(sent('/api/imports/check')).toEqual([]);
});

test('a file that cannot be read can be chosen again', async () => {
  const gone = new File(['x'], 'gone.csv');
  gone.arrayBuffer = () => Promise.reject(new DOMException('gone', 'NotFoundError'));
  const {user} = await importFile({[CHECK]: ready}, gone);
  expect(await screen.findByRole('alert')).toHaveTextContent("couldn't be read");
  await user.upload(panel().getByLabelText('Choose a file'), FILE);
  expect(await button(/^Add/)).toBeEnabled();
});

test('a check that fails can be repeated', async () => {
  const {user} = await importFile({[CHECK]: inTurn(failure(500, 'internal', 'Something went wrong.'), ready)});
  expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong.');
  await user.click(await button('Check it again'));
  expect(await button(/^Add/)).toBeEnabled();
});

// --- Downloading tickers ---------------------------------------------------------

test('the tickers that are missing are downloaded one by one', async () => {
  const second = later();
  const {sent} = await importFile({
    [CHECK]: inTurn(missing('A.MC', 'B.MC'), ready),
    [TICKERS]: inTurn({symbol: 'A.MC'}, second.answer),
  });
  expect(await panel().findByText('Downloading 2 of 2: B.MC…')).toBeVisible();
  second.arrive({symbol: 'B.MC'});
  expect(await button(/^Add/)).toBeEnabled();
  expect(sent('/api/imports/tickers').map(({body}) => body)).toEqual([{symbol: 'A.MC'}, {symbol: 'B.MC'}]);
});

test('trying again goes on with the tickers that are left', async () => {
  const {user, sent} = await importFile({
    [CHECK]: inTurn(missing('A.MC', 'B.MC'), missing('B.MC'), ready),
    [TICKERS]: inTurn({symbol: 'A.MC'}, LIMIT, {symbol: 'B.MC'}),
  });
  expect(await screen.findByRole('alert')).toHaveTextContent('Wait some minutes and try again.');
  await user.click(await button('Try again'));
  expect(await button(/^Add/)).toBeEnabled();
  expect(sent('/api/imports/tickers').map(({body}) => (body as {symbol: string}).symbol)).toEqual([
    'A.MC',
    'B.MC',
    'B.MC',
  ]);
});

test('a ticker that does not exist is wrong, and the others are downloaded', async () => {
  const {user, sent} = await importFile({
    [CHECK]: inTurn(missing('NOPE', 'B.MC'), missing('NOPE'), ready),
    [TICKERS]: inTurn(UNKNOWN, {symbol: 'B.MC'}),
  });
  const wrong = await screen.findByRole('table', {name: 'What is wrong (1)'});
  expect(wrong).toHaveTextContent('Row 2Yahoo Finance has no data for "NOPE".');
  noButton(/again/i); // the same request would fail
  noButton(/^Add/);
  expect(sent('/api/imports/tickers')).toHaveLength(2);
  await user.upload(panel().getByLabelText('Choose another file'), FILE);
  expect(await button(/^Add/)).toBeEnabled();
});

test('a ticker unknown before a failure is still told after trying again', async () => {
  const {user, sent} = await importFile({
    [CHECK]: inTurn(missing('NOPE', 'B.MC'), missing('NOPE', 'B.MC'), missing('NOPE')),
    [TICKERS]: inTurn(UNKNOWN, LIMIT, {symbol: 'B.MC'}),
  });
  await user.click(await button('Try again'));
  expect(await screen.findByRole('table', {name: 'What is wrong (1)'})).toHaveTextContent('NOPE');
  expect(sent('/api/imports/tickers')).toHaveLength(3); // NOPE only once
});

test('another file can be chosen after a download fails', async () => {
  const {user} = await importFile({[CHECK]: inTurn(missing('A.MC'), ready), [TICKERS]: LIMIT});
  await button('Try again');
  await user.upload(panel().getByLabelText('Choose another file'), FILE);
  expect(await button(/^Add/)).toBeEnabled();
});

// --- Stop, late answers and other files ------------------------------------------

test('stopping a check ignores its answer and keeps the file', async () => {
  const slow = later();
  const {user} = await importFile({[CHECK]: inTurn(slow.answer, ready)});
  await user.click(await button('Stop'));
  slow.arrive({...nothing, skipped: [purchase]});
  expect(await button('Check it again')).toBeVisible();
  expect(panel().getByText('mine.csv')).toBeVisible();
  expect(panel().queryByText(/nothing to add/)).toBeNull();
  await user.click(await button('Check it again'));
  expect(await button(/^Add/)).toBeEnabled();
});

test('stopping a download asks for no more tickers', async () => {
  const slow = later();
  const {user, sent} = await importFile({[CHECK]: missing('A.MC', 'B.MC'), [TICKERS]: slow.answer});
  await panel().findByText(/Downloading 1 of 2/);
  await user.click(await button('Stop'));
  slow.arrive({symbol: 'A.MC'});
  expect(await button('Check it again')).toBeVisible();
  await new Promise(resolve => setTimeout(resolve, 20));
  expect(sent('/api/imports/tickers')).toHaveLength(1);
});

test('the answers of a file are ignored once another is chosen', async () => {
  const slow = later();
  const {user} = await importFile({[CHECK]: inTurn(slow.answer, ready)});
  await user.upload(await panel().findByLabelText('Choose another file'), new File(['x'], 'other.csv'));
  expect(await button(/^Add/)).toBeEnabled();
  slow.arrive({...nothing, skipped: [purchase]});
  await new Promise(resolve => setTimeout(resolve, 20));
  expect(panel().getByText('other.csv')).toBeVisible();
  expect(await button(/^Add/)).toBeEnabled();
});

test('cancelling forgets the file', async () => {
  const {user} = await importFile({[CHECK]: ready});
  await user.click(await button('Cancel'));
  await user.click(screen.getByRole('button', {name: 'Import'}));
  expect(panel().queryByText('mine.csv')).toBeNull();
});

test('the import goes on while the customer is on another page', async () => {
  const slow = later();
  const {user} = await importFile({[CHECK]: slow.answer});
  await user.click(screen.getByRole('link', {name: 'Alerts'}));
  await screen.findByRole('heading', {level: 1, name: /Alerts/i});
  slow.arrive(ready);
  await user.click(screen.getByRole('link', {name: 'My portfolio'}));
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  expect(await button(/^Add/)).toBeEnabled();
});

// --- Confirming ------------------------------------------------------------------

test('while it is being recorded it cannot be stopped, repeated or replaced', async () => {
  const slow = later();
  const {user, sent} = await importFile({[CHECK]: ready, [IMPORT]: slow.answer});
  await user.click(await button(/^Add/));
  expect(await button(/^Add/)).toBeDisabled();
  noButton(/Stop|Cancel/);
  expect(panel().queryByLabelText('Choose another file')).toBeNull();
  await user.click(await button(/^Add/));
  slow.arrive({transactions: 1, dividends: 0});
  expect(await panel().findByText('Added 1 transaction.')).toBeVisible();
  expect(sent('/api/imports')).toHaveLength(1);
});

test('a portfolio that has changed gives a new preview, which can be confirmed', async () => {
  const changed = {...ready, agreed: 'two', dividends_added: []};
  const {user, sent} = await importFile({
    [CHECK]: inTurn(ready, changed),
    [IMPORT]: inTurn(failure(409, 'import_changed'), {transactions: 1, dividends: 0}),
  });
  await user.click(await button('Add 1 transaction and 2 choices'));
  expect(await panel().findByText(/has changed since the file was checked, so nothing was imported/)).toBeVisible();
  await user.click(await button('Add 1 transaction'));
  expect(await panel().findByText('Added 1 transaction.')).toBeVisible();
  expect(sent('/api/imports').map(({address}) => address)).toEqual([
    '/api/imports?agreed=one',
    '/api/imports?agreed=two',
  ]);
});

test.each([
  ['the answer does not arrive', () => Promise.reject(new TypeError('connection lost')), true],
  ['the database fails', () => failure(503, 'storage_unavailable'), true],
  ['the app fails', () => failure(500, 'internal'), false],
])('when %s, the file can be checked again', async (_, answer, stops) => {
  const recorded = {...nothing, skipped: [purchase]};
  const {user} = await importFile({[CHECK]: inTurn(ready, recorded), [IMPORT]: answer});
  await user.click(await button(/^Add/));
  if (stops) {
    await user.click(await screen.findByRole('button', {name: 'Try again'}));
    await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  }
  expect(await panel().findByText(/not known whether the file was imported/)).toBeVisible();
  await user.click(await button('Check it again'));
  expect(await panel().findByText(/there is nothing to add/)).toBeVisible();
});

test.each([
  ['checking', {[CHECK]: failure(409, 'customer_changed')}],
  ['downloading', {[CHECK]: missing('A.MC'), [TICKERS]: failure(409, 'customer_changed')}],
  ['recording', {[CHECK]: ready, [IMPORT]: failure(409, 'customer_changed')}],
])('the file is forgotten if another customer has signed in while %s', async (step, answers) => {
  const {user} = await importFile(answers);
  if (step === 'recording') await user.click(await button(/^Add/));
  expect(await screen.findByRole('button', {name: 'Reload'})).toBeVisible();
  const {importing} = await import('./importing');
  expect(importing.current()).toEqual({step: 'closed'});
});

test('a busy app says that nothing was imported, and the file can be checked again', async () => {
  const busy = failure(503, 'files_busy', 'The app is busy, so nothing was imported.');
  const {user} = await importFile({[CHECK]: ready, [IMPORT]: inTurn(busy, {transactions: 1, dividends: 2})});
  await user.click(await button(/^Add/));
  expect(await panel().findByRole('alert')).toHaveTextContent('The app is busy, so nothing was imported.');
  await user.click(await button('Check it again'));
  await user.click(await button(/^Add/));
  expect(await panel().findByText('Added 1 transaction and 2 choices.')).toBeVisible();
});

test('when the session has ended, the sign-in page appears', async () => {
  const signedOut = {...session, customer: null};
  await importFile({
    'GET /api/session': inTurn(session, signedOut),
    [CHECK]: failure(401, 'not_signed_in'),
  });
  expect(await screen.findByRole('button', {name: /Google/})).toBeVisible();
});

test.each([
  [1, 'Check row 2: already recorded with another type', 'it is added as well'],
  [2, 'Check rows 2, 3: already recorded with another type', 'they are added as well'],
])('%i recorded with another type is told, and can be added', async (count, warning, effect) => {
  const added = [2, 3].slice(0, count).map(row => ({...purchase, row, recorded_as: 'scrip'}));
  await importFile({[CHECK]: {...ready, added}});
  const message = await panel().findByText(new RegExp(warning));
  expect(message).toHaveTextContent(effect);
  expect(panel().getAllByRole('cell', {name: 'Buy (already recorded as Scrip dividend)'})).toHaveLength(count);
  expect(await button(new RegExp(`^Add ${count} transaction`))).toBeEnabled();
});

test.each([
  [1, 'Check row 2: it looks like shares that a split already adds'],
  [2, 'Check rows 2, 3: they look like shares that a split already adds'],
])('%i like the shares of a split is told, and can be added', async (count, warning) => {
  const added = [2, 3].slice(0, count).map(row => ({...purchase, row, like_split: '2025-12-24'}));
  await importFile({[CHECK]: {...ready, added}});
  expect(await panel().findByText(new RegExp(warning))).toHaveTextContent('the page asks whether they are the same');
  expect(panel().getAllByRole('cell', {name: '10 (like the split of 2025-12-24)'})).toHaveLength(count);
  expect(await button(new RegExp(`^Add ${count} transaction`))).toBeEnabled();
});
