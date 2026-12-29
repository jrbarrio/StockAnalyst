import {screen, waitFor} from '@testing-library/react';
import {expect, test} from 'vitest';
import {Failure, openApp} from './testing/app';
import {customer, session} from './testing/data';

test('somebody who has not signed in is asked to, and nothing else is requested', async () => {
  const {requests} = openApp('/', {'GET /api/session': {...session, customer: null}});
  expect(await screen.findByRole('button', {name: 'Sign in with Google'})).toBeVisible();
  expect(requests.map(({address}) => address)).toEqual(['/api/session']);
});

test('without the settings of Google nobody can sign in', async () => {
  openApp('/', {'GET /api/session': {sign_in_configured: false, customer: null}});
  expect(await screen.findByText(/Google sign-in is not configured yet/)).toBeVisible();
  expect(screen.queryByRole('button', {name: /Sign in/})).toBeNull();
});

test('a sign-in rejected for lack of an email offers another account', async () => {
  openApp('/?sign_in=no_email', {'GET /api/session': {...session, customer: null}});
  expect(await screen.findByText(/didn't share an email address/)).toBeVisible();
  expect(screen.getByRole('button', {name: 'Sign in with another account'})).toBeVisible();
});

test('the profile shows the account', async () => {
  openApp('/profile');
  expect(await screen.findByText('ana@example.com')).toBeVisible();
  expect(screen.getByText('2026-01-05')).toBeVisible();
  expect(screen.getByText('2026-12-24 09:05')).toBeVisible();
});

test('the profile of an account without a name or dates', async () => {
  const nameless = {...customer, name: null, created_at: null, last_login_at: null};
  openApp('/profile', {'GET /api/session': {...session, customer: nameless}});
  await screen.findByRole('heading', {name: 'My profile'});
  expect(screen.getAllByText('–')).toHaveLength(3);
});

test('an unknown address shows the portfolio', async () => {
  openApp('/nothing-here');
  expect(await screen.findByRole('heading', {name: 'My portfolio'})).toBeVisible();
});

test('the menu closes on choosing a page', async () => {
  const {user} = openApp('/profile');
  const menu = await screen.findByRole('button', {name: 'Open menu'});
  await user.click(menu);
  expect(menu).toHaveAttribute('aria-expanded', 'true');
  await user.click(screen.getByRole('link', {name: 'Alerts'}));
  expect(await screen.findByRole('heading', {name: 'Alerts'})).toBeVisible();
  expect(menu).toHaveAttribute('aria-expanded', 'false');
  await user.click(menu);
  await user.click(screen.getByRole('button', {name: 'Close menu'}));
  expect(menu).toHaveAttribute('aria-expanded', 'false');
});

test('My tickers goes back to the last ticker shown', async () => {
  const {user} = openApp('/stock?symbol=ACME.MC');
  await screen.findByRole('heading', {name: 'Acme Iberia, S.A.'});
  await user.click(screen.getByRole('link', {name: 'My profile'}));
  expect(screen.getByRole('link', {name: 'My tickers'})).toHaveAttribute('href', '/stock?symbol=ACME.MC');
});

test('an outage replaces the page until it is over', async () => {
  const outage = new Failure(503, {code: 'storage_unavailable', message: 'Could not connect to the database.'});
  const {user} = openApp('/alerts', {'GET /api/alerts': outage});
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not connect to the database.');
  expect(screen.queryByRole('heading', {name: 'Alerts'})).toBeNull();
  await user.click(screen.getByRole('button', {name: 'Try again'}));
  expect(await screen.findByRole('alert')).toBeVisible();
});

test('another customer signed in from another tab: the page has to be loaded again', async () => {
  const changed = new Failure(409, {code: 'customer_changed', message: 'Another account has signed in.'});
  openApp('/alerts', {'GET /api/alerts': changed});
  expect(await screen.findByRole('button', {name: 'Reload'})).toBeVisible();
});

test('the page of a customer never becomes that of another one, as it keeps what the first one saw', async () => {
  const ended = new Failure(401, {code: 'not_signed_in', message: 'Sign in to continue.'});
  const luis = {...session, customer: {...customer, id: customer.id + 1, display_name: 'Luis'}};
  const sessions = [session, luis];
  const {user} = openApp('/', {'GET /api/session': () => sessions.shift(), 'GET /api/alerts': ended});
  await user.click(await screen.findByRole('link', {name: 'Alerts'}));
  expect(await screen.findByRole('button', {name: 'Reload'})).toBeVisible();
  expect(screen.getByRole('alert')).toHaveTextContent('Another account has signed in');
  expect(screen.queryByText('Signed in as Luis')).toBeNull();
});

test('a session that has ended asks for the sign-in again', async () => {
  const ended = new Failure(401, {code: 'not_signed_in', message: 'Sign in to continue.'});
  const {requests} = openApp('/alerts', {'GET /api/alerts': ended});
  await waitFor(() => expect(requests.filter(({address}) => address === '/api/session')).toHaveLength(2));
});

test('an error that the API does not describe has a general message', async () => {
  openApp('/alerts', {'GET /api/alerts': new Failure(500, null)});
  expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong.');
});

test('a failed log-out says so', async () => {
  const {user} = openApp('/profile', {
    'POST /logout': new Failure(403, {code: 'forbidden_origin', message: 'Changes are only accepted from the app.'}),
  });
  await user.click(await screen.findByRole('button', {name: 'Log out'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('Changes are only accepted from the app.');
});
