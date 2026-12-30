import {onlineManager} from '@tanstack/react-query';
import {act, screen, waitFor, within} from '@testing-library/react';
import type {UserEvent} from '@testing-library/user-event';
import {expect, test, vi} from 'vitest';
import {Attachment, Failure, openApp} from '../testing/app';
import {customer, session} from '../testing/data';

const button = () => screen.findByRole('button', {name: 'Account: Ana Example'});
const menu = () => screen.getByRole('group', {name: 'Account'});

async function choose(user: UserEvent, name: string) {
  await user.click(await button());
  await user.click(within(menu()).getByRole('button', {name}));
}

/** Where the page goes when it is loaded again. */
function reloads() {
  const go = vi.fn();
  vi.stubGlobal('location', {...window.location, assign: go});
  return go;
}

test.each([
  ['a name', 'Ana Example'],
  ['an email, without a name', 'ana@example.com'],
  ['a name with HTML', '<img src=x onerror=alert(1)>'],
])('the menu says who is signed in: %s', async (_, name) => {
  const {user} = openApp('/alerts', {'GET /api/session': {...session, customer: {...customer, display_name: name}}});
  await user.click(await screen.findByRole('button', {name: `Account: ${name}`}));
  expect(menu()).toHaveAccessibleDescription(`Signed in as ${name}`);
  expect(within(menu()).getByText(`Signed in as ${name}`)).toBeVisible();
  expect(document.querySelector('img')).toBeNull();
});

test('nothing of the account is left in the sidebar', async () => {
  openApp('/alerts');
  await button();
  const sidebar = within(screen.getByRole('complementary'));
  expect(sidebar.getAllByRole('link').map(({textContent}) => textContent)).toEqual([
    'My portfolio',
    'My tickers',
    'Alerts',
  ]);
  expect(sidebar.queryByText(/Signed in as|Log out|My profile/)).toBeNull();
});

test.each(['/', '/stock', '/alerts'])('My profile is opened from %s, and marked while it is shown', async address => {
  const {user} = openApp(address);
  await user.click(await button());
  const profile = () => within(menu()).getByRole('button', {name: 'My profile'});
  expect(profile()).not.toHaveAttribute('aria-current');
  await user.click(profile());
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent('My profile');
  expect(await button()).toHaveFocus();
  await user.click(await button());
  expect(profile()).toHaveAttribute('aria-current', 'true');
  await user.click(profile());
  expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('My profile');
});

test('logging out is asked for once, and loads the page again', async () => {
  const go = reloads();
  let leave: (left: undefined) => void = () => {};
  const {user, requests} = openApp('/alerts', {'POST /logout': () => new Promise(resolve => (leave = resolve))});
  await choose(user, 'Log out');
  expect(await button()).toBeDisabled();
  await user.click(await button());
  expect(screen.queryByRole('group', {name: 'Account'})).toBeNull();
  expect(go).not.toHaveBeenCalled();
  await act(async () => leave(undefined));
  await waitFor(() => expect(go).toHaveBeenCalledWith('/'));
  expect(await button()).toBeDisabled(); // until the new page comes
  expect(requests.filter(({address}) => address === '/logout')).toHaveLength(1);
});

test.each([
  ['forbidden_origin', 403],
  ['internal', 500],
])('%s is said by the bar, on whatever page, and logging out can be tried again', async (code, status) => {
  const go = reloads();
  let answer: (failure: unknown) => void = () => {};
  const answers = [new Promise(resolve => (answer = resolve)), undefined];
  const {user} = openApp('/alerts', {'POST /logout': () => answers.shift()});
  await choose(user, 'Log out');
  await user.click(screen.getByRole('link', {name: 'My portfolio'}));
  await act(async () => answer(new Failure(status, {code, message: 'It failed.'})));
  expect(await screen.findByRole('alert')).toHaveTextContent('You are still signed in. It failed.');
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent('My portfolio');
  expect(go).not.toHaveBeenCalled();
  await choose(user, 'Log out');
  await waitFor(() => expect(go).toHaveBeenCalledWith('/'));
  expect(screen.queryByRole('alert')).toBeNull();
});

test('without an answer to the log-out only the page says so, and the account is still in the bar', async () => {
  const {user} = openApp('/alerts', {
    'POST /logout': () => {
      throw new TypeError('Failed to fetch');
    },
  });
  await choose(user, 'Log out');
  expect(await screen.findAllByRole('alert')).toHaveLength(1);
  expect(screen.getByRole('main')).toContainElement(screen.getByRole('alert'));
  expect(await button()).toBeEnabled();
  await user.click(screen.getByRole('button', {name: 'Try again'}));
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent('Alerts');
  expect(screen.queryByRole('alert')).toBeNull();
});

test.each([
  ['logging out', 'POST /logout', 'Account: Ana Example', 'Log out'],
  ['a file', 'GET /api/export/csv', 'Export', /^CSV/],
  ['a language', 'PUT /api/session/language', 'Language: English', 'Español'],
])('without a network, %s fails at once and is not sent later', async (_, request, menuName, option) => {
  const asked = vi.fn(() => {
    throw new TypeError('Failed to fetch');
  });
  const {user} = openApp('/', {[request]: asked});
  await user.click(await screen.findByRole('button', {name: menuName}));
  onlineManager.setOnline(false);
  try {
    await user.click(screen.getByRole('button', {name: option}));
    expect(await screen.findByRole('alert')).toBeVisible();
  } finally {
    await act(async () => onlineManager.setOnline(true));
  }
  expect(asked).toHaveBeenCalledOnce();
});

test('a file that arrives while logging out is still saved, as the customer asked for it before', async () => {
  const saved = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  URL.createObjectURL = vi.fn(() => 'blob:file');
  let arrive: (file: unknown) => void = () => {};
  const {user} = openApp('/', {
    'GET /api/export/csv': new Promise(resolve => (arrive = resolve)),
    'POST /logout': new Promise(() => {}),
  });
  await user.click(await screen.findByRole('button', {name: 'Export'}));
  await user.click(screen.getByRole('button', {name: /^CSV/}));
  await choose(user, 'Log out');
  await act(async () => arrive(new Attachment('mine.csv', 'Date')));
  await waitFor(() => expect(saved).toHaveBeenCalledOnce());
  saved.mockRestore();
});

const visitor = {...session, customer: null};

test.each([
  ['', 'Sign in with Google'],
  ['?sign_in=no_email', 'Sign in with another account'],
  ['?sign_in=no_database', 'Sign in with Google'],
  ['?sign_in=failed', 'Sign in with Google'],
])('a visitor at "/%s" signs in from the bar', async (address, name) => {
  openApp(`/${address}`, {'GET /api/session': visitor});
  const signIn = await screen.findByRole('button', {name});
  expect(screen.getByRole('banner')).toContainElement(signIn);
  expect(within(screen.getByRole('main')).queryByRole('button')).toBeNull();
  expect(screen.getByText('The button to sign in is at the top right of the page.')).toBeVisible();
  expect(screen.queryAllByRole('status')).toHaveLength(address ? 1 : 0);
  expect(screen.queryByRole('button', {name: /^Account/})).toBeNull();
});

test('without Google configured there is no button, and nothing says where it is', async () => {
  openApp('/', {'GET /api/session': {...visitor, sign_in_configured: false}});
  expect(await screen.findByText(/not configured yet/)).toBeVisible();
  expect(screen.queryByRole('button', {name: /^Sign in/})).toBeNull();
  expect(screen.queryByText(/The button to sign in/)).toBeNull();
});
