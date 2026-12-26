import {screen, waitFor, within} from '@testing-library/react';
import {expect, test} from 'vitest';
import type {Schemas} from '../../api/client';
import {Failure, openApp} from '../../testing/app';
import {transactions} from '../../testing/data';

type Transaction = Schemas['Transaction'];

const LIST = 'GET /api/transactions';
const CHOICE = 'PUT /api/transactions/splits/SAN.MC/2020-11-16';
const SAME = "Same shares: don't count the split";
const DIFFERENT = 'Different: count both';
const DONT_COUNT = "Don't count the split of SAN.MC, 2020-11-16";
const COUNT = 'Count the split of SAN.MC, 2020-11-16';

const [example] = transactions;
const purchase: Transaction = {
  ...example!,
  id: 9,
  symbol: 'SAN.MC',
  type: 'buy',
  recorded_type: 'buy',
  date: '2020-12-03',
  shares: 260,
  price: 2.4,
  amount: 624,
};
const split: Transaction = {
  ...purchase,
  id: null,
  type: 'split',
  recorded_type: null,
  date: '2020-11-16',
  price: 0,
  amount: null,
  split_ratio: 1.043478,
  counted: true,
};
const asked: Transaction = {
  ...split,
  looks_recorded_by: {id: 9, type: 'buy', date: '2020-12-03', shares: 260, price: 2.4},
};
const notCounted: Transaction = {...split, shares: 0, counted: false, shares_left_out: 260};
const chosen = (counted: boolean) => ({symbol: 'SAN.MC', date: '2020-11-16', counted, shares: 260});

/** `history` is what the server has: change its `rows` as the server would. */
async function openHistory(rows: Transaction[], choose: (history: {rows: Transaction[]}) => unknown, changes = {}) {
  const history = {rows};
  const app = openApp('/', {[LIST]: () => history.rows, [CHOICE]: () => choose(history), ...changes});
  await app.user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  await screen.findByText(/Transaction history/);
  return {...app, history, press: (name: string) => app.user.click(screen.getByRole('button', {name}))};
}

const question = () => screen.queryByRole('group', {name: 'Split of SAN.MC, 2020-11-16'});
const readings = (requests: {method: string; address: string}[]) =>
  requests.filter(({method, address}) => method === 'GET' && address === '/api/transactions').length;

function later<T>() {
  let answer!: (value: T) => void;
  const promise = new Promise<T>(resolve => (answer = resolve));
  return {promise, answer};
}

test('the same shares: the split stops counting, and its row can make it count again', async () => {
  const {press, requests} = await openHistory([asked, purchase], history => {
    const counted = history.rows[0] === notCounted;
    history.rows = [counted ? split : notCounted, purchase];
    return chosen(counted);
  });
  expect(question()).toHaveTextContent(
    'The split of SAN.MC on 2020-11-16 already added 260 shares, and you recorded a purchase of 260 on 2020-12-03.',
  );
  await press(SAME);
  expect(await screen.findByText(/no longer counts: 260 shares fewer\. .*change their type to Scrip/)).toBeVisible();
  expect(question()).toBeNull();
  expect(requests).toContainEqual({
    method: 'PUT',
    address: '/api/transactions/splits/SAN.MC/2020-11-16',
    body: {counted: false, purchase_id: 9},
  });
  const row = screen.getByRole('button', {name: COUNT}).closest('tr')!;
  expect(within(row).getByRole('cell', {name: /Split, not counted/})).toBeVisible();
  expect(within(row).queryByText('+260')).toBeNull();
  expect(screen.getByText(/no longer counts/).closest('[tabindex]')).toHaveFocus();

  await press(COUNT);
  expect(await screen.findByText(/counts again: it adds 260 shares/)).toBeVisible();
  expect(screen.queryByText(/no longer counts/)).toBeNull();
  expect(requests.at(-1)?.method).toBe('GET');
  expect(requests.findLast(({method}) => method === 'PUT')?.body).toEqual({counted: true, purchase_id: null});
  await waitFor(() => expect(screen.getByRole('button', {name: DONT_COUNT})).toHaveFocus());
});

test('different shares: both count, and the question goes', async () => {
  const {press, requests} = await openHistory([asked, purchase], history => {
    history.rows = [split, purchase];
    return chosen(true);
  });
  await press(DIFFERENT);
  expect(await screen.findByText(/the shares that you recorded both count, as before/)).toBeVisible();
  expect(question()).toBeNull();
  expect(screen.getByText('+260')).toBeVisible();
  expect(requests.find(({method}) => method === 'PUT')?.body).toEqual({counted: true, purchase_id: 9});
});

test.each([
  ['a scrip dividend', {type: 'scrip' as const}],
  ['a free purchase', {price: 0}],
])('%s has no cost to explain', async (_, changes) => {
  const recorded = {...asked, looks_recorded_by: {...asked.looks_recorded_by!, ...changes}};
  const {press} = await openHistory([recorded, purchase], history => {
    history.rows = [notCounted, purchase];
    return chosen(false);
  });
  await press(SAME);
  expect(
    await screen.findByText('The split of SAN.MC on 2020-11-16 no longer counts: 260 shares fewer.'),
  ).toBeVisible();
});

test('a reverse split has no button', async () => {
  await openHistory([{...split, shares: -8, split_ratio: 0.25}], () => undefined);
  expect(screen.getByText('-8')).toBeVisible();
  expect(screen.queryByRole('button', {name: /the split of/})).toBeNull();
});

test.each([
  [4, 'And 1 more question like this.'],
  [5, 'And 2 more questions like these.'],
])('of %i questions three are shown', async (count, rest) => {
  const rows = Array.from({length: count}, (_, year) => ({...asked, date: `201${year}-11-16`}));
  await openHistory(rows, () => undefined);
  expect(screen.getAllByRole('group', {name: /^Split of/})).toHaveLength(3);
  expect(screen.getByText(rest)).toBeVisible();
});

test('nothing else can be changed until the history has been read again', async () => {
  const choice = later<unknown>(),
    reading = later<unknown>();
  let isRead = false;
  const {press, requests} = await openHistory([asked, purchase], () => choice.promise, {
    [LIST]: () => (isRead ? reading.promise : ((isRead = true), [asked, purchase])),
  });
  const buttons = () => screen.getAllByRole('button', {name: /the split|^Different|^Change type|^Delete/});
  await press(SAME);
  buttons().forEach(button => expect(button).toBeDisabled());
  choice.answer(chosen(false));
  await waitFor(() => expect(readings(requests)).toBe(2));
  expect(buttons()).toHaveLength(5);
  buttons().forEach(button => expect(button).toBeDisabled());
  reading.answer([notCounted, purchase]);
  expect(await screen.findByText(/no longer counts/)).toBeVisible();
  buttons().forEach(button => expect(button).toBeEnabled());
  expect(requests.filter(({method}) => method === 'PUT')).toHaveLength(1);
});

test.each([
  ['a sale lacks shares', 409, 'oversold', [asked, purchase], true],
  ['the purchase was deleted', 409, 'question_changed', [split], false],
  ['the split no longer applies', 404, 'split_not_found', [purchase], false],
  ['too many changes at once', 503, 'changes_busy', [asked, purchase], true],
])('refused because %s: the reason, and what is recorded now', async (_, status, code, left, isAsked) => {
  const {press, requests} = await openHistory([asked, purchase], history => {
    history.rows = left;
    return new Failure(status, {code, message: 'The reason.'});
  });
  await press(SAME);
  expect(await screen.findByRole('alert')).toHaveTextContent('The reason.');
  expect(screen.getByRole('alert').parentElement).toHaveFocus();
  expect(readings(requests)).toBe(2);
  expect(question() !== null).toBe(isAsked);
  expect(screen.queryByText(/no longer counts/)).toBeNull();
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
  screen.queryAllByRole('button', {name: /Same|the split of/}).forEach(button => expect(button).toBeEnabled());
});

test('after a refusal another answer can be given, and only the last one is told', async () => {
  let refuses = true;
  const {press} = await openHistory([asked, purchase], history => {
    if (refuses) return new Failure(409, {code: 'oversold', message: 'Not enough shares.'});
    history.rows = [split, purchase];
    return chosen(true);
  });
  await press(SAME);
  expect(await screen.findByRole('alert')).toHaveTextContent('Not enough shares.');
  refuses = false;
  await press(DIFFERENT);
  expect(await screen.findByText(/both count, as before/)).toBeVisible();
  expect(screen.queryByRole('alert')).toBeNull();
});

test('without an answer the page stops, and trying again shows what was chosen', async () => {
  const {press, user} = await openHistory([asked, purchase], history => {
    history.rows = [notCounted, purchase]; // it was made, but its answer was lost
    throw new TypeError('Failed to fetch');
  });
  await press(SAME);
  await user.click(await screen.findByRole('button', {name: 'Try again'}));
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  expect(await screen.findByRole('button', {name: COUNT})).toBeEnabled();
  expect(question()).toBeNull();
});

test('a history that cannot be read again after the choice says so, without questions', async () => {
  let isRead = false;
  const {press} = await openHistory([asked, purchase], () => chosen(false), {
    [LIST]: () =>
      isRead ? new Failure(500, {code: 'internal', message: 'It failed.'}) : ((isRead = true), [asked, purchase]),
  });
  await press(SAME);
  expect(await screen.findByText('It failed.')).toBeVisible();
  expect(question()).toBeNull();
});

test('deleting the purchase instead of answering takes the question away', async () => {
  const {press, history} = await openHistory([asked, purchase], () => undefined, {
    'DELETE /api/transactions/9': () => {
      history.rows = [split];
      return undefined;
    },
  });
  await press('Delete');
  await waitFor(() => expect(question()).toBeNull());
  expect(screen.getByRole('button', {name: DONT_COUNT})).toBeEnabled();
});

test('a choice goes on if another tab of the page is opened', async () => {
  const choice = later<unknown>();
  const {press, user, history} = await openHistory([asked, purchase], () => choice.promise);
  await press(SAME);
  await user.click(screen.getByRole('tab', {name: 'Dividends'}));
  history.rows = [notCounted, purchase];
  choice.answer(chosen(false));
  await user.click(screen.getByRole('tab', {name: 'Transactions'}));
  expect(await screen.findByRole('button', {name: COUNT})).toBeEnabled();
});
