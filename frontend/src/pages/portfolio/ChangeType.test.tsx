import {act, screen, waitFor, within} from '@testing-library/react';
import {expect, test} from 'vitest';
import {queryClient} from '../../api/queries';
import {Failure, openApp} from '../../testing/app';
import {transactions} from '../../testing/data';

const CHANGE = 'PUT /api/transactions/2/type';
const LIST = 'GET /api/transactions';
const [recorded] = transactions; // 5 FLAT.MC, a scrip dividend, with the id 2
const changed = {
  symbol: 'FLAT.MC',
  type: 'buy',
  date: '2026-09-20',
  shares: 5,
  marked_as_cash: null,
  recognized_for: null,
};

async function openHistory(changes = {}) {
  const app = openApp('/', changes);
  await app.user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  await screen.findByText(/Transaction history/);
  const changeTo = async (type: string) => {
    await app.user.click(changeButtons()[0]!);
    await app.user.click(within(list()).getByRole('button', {name: type}));
  };
  return {...app, changeTo};
}

const changeButtons = () => screen.getAllByRole('button', {name: 'Change type'});
const list = () => screen.getByRole('group', {name: 'Type of 5 FLAT.MC, 2026-09-20'});
const isListOpen = () => screen.queryByRole('group', {name: /^Type of/}) !== null;

function later<T>() {
  let answer!: (value: T) => void;
  const promise = new Promise<T>(resolve => (answer = resolve));
  return {promise, answer};
}

test('the list has the other three types, and splits have none', async () => {
  const {user} = await openHistory();
  expect(changeButtons()).toHaveLength(transactions.filter(({id}) => id !== null).length);
  await user.click(changeButtons()[0]!);
  expect(list()).toHaveTextContent('Recorded as Scrip dividend');
  const types = within(list()).getAllByRole('button', {hidden: true});
  expect(types.map(type => type.textContent)).toEqual(['Buy', 'Company equity', 'Sell']);
  expect(types[0]).toHaveFocus();
});

test('Escape, the button and the rest of the page close the list, and nothing is sent', async () => {
  const {user, requests} = await openHistory();
  await user.click(changeButtons()[0]!);
  await user.keyboard('{Escape}');
  expect(isListOpen()).toBe(false);
  expect(changeButtons()[0]).toHaveFocus();
  await user.click(changeButtons()[0]!);
  await user.click(changeButtons()[0]!);
  expect(isListOpen()).toBe(false);
  await user.click(changeButtons()[0]!);
  await user.click(screen.getByText(/Transaction history/));
  expect(isListOpen()).toBe(false);
  expect(requests.filter(({method}) => method !== 'GET')).toEqual([]);
});

test.each([
  [{}, 'Changed 5 FLAT.MC of 2026-09-20 to Buy.'],
  [{marked_as_cash: '2026-09-15'}, 'to Buy. Its dividend of 2026-09-15 is now marked as Cash.'],
  [{recognized_for: '2026-09-15'}, 'counts as the shares of the dividend of 2026-09-15'],
])('what the change did is told: %o', async (effect, message) => {
  const {requests, changeTo} = await openHistory({[CHANGE]: {...changed, ...effect}});
  await changeTo('Buy');
  expect(await screen.findByText(new RegExp(message))).toBeVisible();
  expect(requests).toContainEqual({method: 'PUT', address: '/api/transactions/2/type', body: {type: 'buy'}});
  expect(requests.filter(({address}) => address === '/api/transactions')).toHaveLength(2);
  await waitFor(() => expect(changeButtons()[0]).toHaveFocus());
});

test('a recognized purchase can be made a scrip dividend, and its help says why it is shown so', async () => {
  const {user} = await openHistory({[LIST]: [{...recorded, recorded_type: 'buy'}]});
  await user.click(changeButtons()[0]!);
  expect(list()).toHaveTextContent('Recorded as Buy');
  expect(within(list()).getByRole('button', {name: 'Scrip dividend'})).toBeVisible();
  within(screen.getByRole('cell', {name: /^Scrip/}))
    .getByRole('button', {name: 'Help'})
    .focus();
  expect(await screen.findByRole('tooltip', {hidden: true})).toHaveTextContent(/Recorded as Buy, but it counts as/);
});

test('nothing else can be changed until the history has been read again', async () => {
  const change = later<unknown>(),
    reading = later<unknown>();
  let readings = 0;
  const {changeTo, requests} = await openHistory({
    [CHANGE]: () => change.promise,
    [LIST]: () => (readings++ ? reading.promise : transactions),
  });
  const buttons = () => [...changeButtons(), ...screen.getAllByRole('button', {name: 'Delete'})];
  await changeTo('Buy');
  buttons().forEach(button => expect(button).toBeDisabled());
  change.answer(changed);
  await waitFor(() => expect(readings).toBe(2));
  buttons().forEach(button => expect(button).toBeDisabled());
  reading.answer([{...recorded, type: 'buy', recorded_type: 'buy'}]);
  expect(await screen.findByText(/^Changed 5 FLAT.MC/)).toBeVisible();
  buttons().forEach(button => expect(button).toBeEnabled());
  expect(requests.filter(({method}) => method === 'PUT')).toHaveLength(1);
});

test.each([
  [409, 'oversold', "Can't change the type: there wouldn't be enough shares."],
  [500, 'internal', 'Something went wrong.'],
])('after an error %i the history is read again and another change can be made', async (status, code, message) => {
  let fails = true;
  const {changeTo, requests} = await openHistory({
    [CHANGE]: () => (fails ? new Failure(status, {code, message}) : changed),
  });
  await changeTo('Sell');
  expect(await screen.findByRole('alert')).toHaveTextContent(message);
  await waitFor(() => expect(requests.filter(({address}) => address === '/api/transactions')).toHaveLength(2));
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
  fails = false;
  await changeTo('Buy');
  expect(await screen.findByText(/^Changed 5 FLAT.MC/)).toBeVisible();
  expect(screen.queryByRole('alert')).toBeNull();
});

test('a transaction deleted in another tab goes, and the message stays, also without any other', async () => {
  const message = 'This transaction is no longer recorded, so nothing was changed.';
  let there = true;
  const {changeTo} = await openHistory({
    [LIST]: () => (there ? [recorded] : []),
    [CHANGE]: () => {
      there = false;
      return new Failure(404, {code: 'transaction_not_found', message});
    },
  });
  await changeTo('Buy');
  expect(await screen.findByText('No transactions yet.')).toBeVisible();
  expect(screen.getByRole('alert')).toHaveTextContent(message);
});

test('only the last change or deletion is told', async () => {
  const {user, changeTo} = await openHistory({
    [CHANGE]: changed,
    'DELETE /api/transactions/2': new Failure(409, {code: 'oversold', message: "Can't delete it."}),
  });
  await changeTo('Buy');
  expect(await screen.findByText(/^Changed 5/)).toBeVisible();
  await user.click(screen.getAllByRole('button', {name: 'Delete'})[0]!);
  expect(await screen.findByRole('alert')).toHaveTextContent("Can't delete it.");
  expect(screen.queryByText(/^Changed 5/)).toBeNull();
  await changeTo('Buy');
  expect(await screen.findByText(/^Changed 5/)).toBeVisible();
  expect(screen.queryByRole('alert')).toBeNull();
});

test('without an answer the page stops, and trying again shows the type that it has', async () => {
  let answers = true;
  const {user, changeTo} = await openHistory({
    [CHANGE]: () => {
      answers = false; // it was made, but its answer was lost
      throw new TypeError('Failed to fetch');
    },
    [LIST]: () => (answers ? [recorded] : [{...recorded, type: 'buy', recorded_type: 'buy'}]),
  });
  await changeTo('Buy');
  await user.click(await screen.findByRole('button', {name: 'Try again'}));
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  expect(await screen.findByRole('cell', {name: 'Buy'})).toBeVisible();
  expect(changeButtons()[0]).toBeEnabled();
});

test('a history that cannot be read again after the change says so', async () => {
  let readings = 0;
  const {changeTo} = await openHistory({
    [CHANGE]: changed,
    [LIST]: () => (readings++ ? new Failure(500, {code: 'internal', message: 'It failed.'}) : transactions),
  });
  await changeTo('Buy');
  expect(await screen.findByText('It failed.')).toBeVisible();
});

test('a change goes on if another tab of the page is opened', async () => {
  const change = later<unknown>();
  let isBuy = false;
  const {user, changeTo} = await openHistory({
    [CHANGE]: () => change.promise,
    [LIST]: () => [isBuy ? {...recorded, type: 'buy', recorded_type: 'buy'} : recorded],
  });
  await changeTo('Buy');
  await user.click(screen.getByRole('tab', {name: 'Dividends'}));
  isBuy = true;
  change.answer(changed);
  await user.click(screen.getByRole('tab', {name: 'Transactions'}));
  expect(await screen.findByRole('cell', {name: 'Buy'})).toBeVisible();
});

test.each([
  ['Change type', CHANGE],
  ['Delete', 'DELETE /api/transactions/2'],
])('after an error of %s nothing can be changed until the history has been read again', async (action, request) => {
  const reading = later<unknown>();
  let readings = 0;
  const {user, changeTo} = await openHistory({
    [request]: new Failure(404, {code: 'transaction_not_found', message: 'No longer recorded.'}),
    [LIST]: () => (readings++ ? reading.promise : transactions),
  });
  if (action === 'Delete') await user.click(screen.getAllByRole('button', {name: 'Delete'})[0]!);
  else await changeTo('Buy');
  await waitFor(() => expect(readings).toBe(2));
  changeButtons().forEach(button => expect(button).toBeDisabled());
  reading.answer(transactions.slice(1));
  expect(await screen.findByRole('alert')).toHaveTextContent('No longer recorded.');
  changeButtons().forEach(button => expect(button).toBeEnabled());
  expect(screen.queryByRole('cell', {name: '2026-09-20'})).toBeNull();
});

test('the list still closes if the type that had the focus is recorded in another tab', async () => {
  let type = 'scrip';
  const {user} = await openHistory({[LIST]: () => [{...recorded, type, recorded_type: type}]});
  await user.click(changeButtons()[0]!);
  expect(within(list()).getByRole('button', {name: 'Buy'})).toHaveFocus();
  type = 'buy';
  await act(() => queryClient.invalidateQueries());
  expect(await within(list()).findByText(/Recorded as Buy/)).toBeVisible();
  await user.keyboard('{Escape}');
  expect(isListOpen()).toBe(false);
});
