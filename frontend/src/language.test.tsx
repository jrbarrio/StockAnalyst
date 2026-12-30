import {act, screen, waitFor, within} from '@testing-library/react';
import type {UserEvent} from '@testing-library/user-event';
import Plotly from 'plotly.js-finance-dist-min';
import {afterEach, expect, test, vi} from 'vitest';
import {discardKeptData, exportPortfolio, queryClient, sessionQuery} from './api/queries';
import {browserLanguage, currentLanguage, setLanguage} from './language';
import {Attachment, Failure, openApp, serve} from './testing/app';
import {session} from './testing/data';
import {savedFiles} from './testing/downloads';

savedFiles();

const speaks = (...languages: string[]) => vi.spyOn(navigator, 'languages', 'get').mockReturnValue(languages);
afterEach(() => void vi.restoreAllMocks());

const visitor = {'GET /api/session': {...session, customer: null}};
const account = (language: 'en' | 'es' | null) => ({
  'GET /api/session': {...session, customer: {...session.customer!, language}},
});

const menuButton = () => screen.getByRole('button', {name: /^(Language|Idioma): /});
const options = () => within(screen.getByRole('group', {name: /^(Language|Idioma)$/})).getAllByRole('button');

async function choose(user: UserEvent, name: string) {
  await user.click(await screen.findByRole('button', {name: /^(Language|Idioma): /}));
  await user.click(options().find(option => option.textContent === name)!);
}

test.each([
  [['es-MX', 'en'], 'es'],
  [['en-GB', 'es'], 'en'],
  [['fr', 'es-ES', 'en'], 'es'],
  [['fr', 'de'], 'en'],
  [['est'], 'en'],
  [[], 'en'],
])('a browser in %j sees the app in %s', (languages, expected) => {
  speaks(...languages);
  expect(browserLanguage()).toBe(expected);
});

test.each([
  ['es', 'en', 'Mi perfil'],
  ['en', 'es', 'My profile'],
  [null, 'es', 'Mi perfil'],
] as const)('an account in %s with a browser in %s', async (language, browser, title) => {
  speaks(browser);
  openApp('/profile', account(language));
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent(title);
  expect(document.documentElement.lang).toBe(currentLanguage());
});

test('the page changes when the server has saved the language', async () => {
  let save: (saved: undefined) => void = () => {};
  const {user, requests} = openApp('/profile', {
    'PUT /api/session/language': () => new Promise(resolve => (save = resolve)),
  });
  await choose(user, 'Español');
  await choose(user, 'Español');
  expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('My profile');
  expect(menuButton()).toHaveAccessibleName('Language: Español'); // the one that is being saved
  await act(async () => save(undefined));
  await waitFor(() => expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('Mi perfil'));
  expect(menuButton()).toHaveAccessibleName('Idioma: Español');
  expect(requests.filter(({method}) => method === 'PUT').map(({body}) => body)).toEqual([{language: 'es'}]);
});

test('of two languages chosen in a row, the last one stays', async () => {
  const saves: ((saved: undefined) => void)[] = [];
  const {user, requests} = openApp('/profile', {
    'PUT /api/session/language': () => new Promise(resolve => saves.push(resolve)),
  });
  await choose(user, 'Español');
  await choose(user, 'English');
  expect(saves).toHaveLength(1); // the second waits for the first one, so it can't arrive before
  await act(async () => saves[0]!(undefined));
  await waitFor(() => expect(saves).toHaveLength(2));
  await act(async () => saves[1]!(undefined));
  await waitFor(() => expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('My profile'));
  expect(menuButton()).toHaveAccessibleName('Language: English');
  expect(requests.filter(({method}) => method === 'PUT').map(({body}) => body)).toEqual([
    {language: 'es'},
    {language: 'en'},
  ]);
});

const refused = () => new Failure(500, {code: 'internal', message: 'It failed.'});

test('a language that is not saved leaves the page as it was, says so on any page, and can be chosen again', async () => {
  const answers = [refused(), refused(), undefined];
  const {user} = openApp('/profile', {'PUT /api/session/language': () => answers.shift()});
  await choose(user, 'Español');
  expect(await screen.findByRole('alert')).toHaveTextContent('The language was not changed. It failed.');
  expect(menuButton()).toHaveAccessibleName('Language: English');
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
  await user.click(screen.getByRole('link', {name: 'Alerts'}));
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent('Alerts');
  expect(screen.getByRole('alert')).toBeVisible();

  await user.click(screen.getByRole('button', {name: 'Close'}));
  expect(screen.queryByRole('alert')).toBeNull();
  await user.tab();
  expect(screen.getByRole('button', {name: 'Open menu'})).toHaveFocus(); // the first of the bar

  await choose(user, 'Español');
  expect(await screen.findByRole('alert')).toBeVisible();
  await choose(user, 'Español');
  await waitFor(() => expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('Alertas'));
  expect(screen.queryByRole('alert')).toBeNull();
});

test('without an answer only the page says so, and after trying again the language can be chosen', async () => {
  let answers = false;
  const {user} = openApp('/profile', {
    'PUT /api/session/language': () => {
      if (!answers) throw new TypeError('Failed to fetch');
    },
  });
  await choose(user, 'Español');
  expect(await screen.findAllByRole('alert')).toHaveLength(1);
  expect(menuButton()).toHaveAccessibleName('Language: English');
  answers = true;
  await user.click(screen.getByRole('button', {name: 'Try again'}));
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent('My profile');
  expect(screen.queryByRole('alert')).toBeNull();
  await choose(user, 'Español');
  await waitFor(() => expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('Mi perfil'));
});

test('a language that is saved after going to another page changes that one', async () => {
  let save: (saved: undefined) => void = () => {};
  const {user} = openApp('/profile', {
    'PUT /api/session/language': () => new Promise(resolve => (save = resolve)),
  });
  await choose(user, 'Español');
  await user.click(screen.getByRole('link', {name: 'Alerts'}));
  await act(async () => save(undefined));
  await waitFor(() => expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('Alertas'));
});

test('a language that is saved once the session has ended does not change the sign-in page', async () => {
  let save: (saved: undefined) => void = () => {};
  let current: unknown = session;
  const {user} = openApp('/profile', {
    'GET /api/session': () => current,
    'PUT /api/session/language': () => new Promise(resolve => (save = resolve)),
  });
  await choose(user, 'Español');
  current = visitor['GET /api/session'];
  await act(() => queryClient.invalidateQueries({queryKey: sessionQuery.queryKey}));
  expect(await screen.findByRole('button', {name: 'Sign in with Google'})).toBeVisible();
  await act(async () => save(undefined));
  await act(() => new Promise(resolve => setTimeout(resolve, 50)));
  expect(screen.getByRole('button', {name: 'Sign in with Google'})).toBeVisible();
});

test.each([
  ['Acciones', 'Shares', '1.234', '"1.234" can be read in two ways'],
  ['Precio por acción', 'Price per share', '1.234', '"1.234" can be read in two ways'],
  ['Acciones', 'Shares', '1.234{Home}1', '"11.234" can be read in two ways'],
])('%s typed in Spanish is not read in another way in English', async (spanish, english, typed, message) => {
  const {user, requests} = openApp('/');
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  act(() => setLanguage('es'));
  await user.type(await screen.findByLabelText('Ticker', {selector: 'input'}), 'TEF.MC');
  const [before, after] = typed.split('{Home}');
  await user.type(screen.getByLabelText(spanish), before!);
  act(() => setLanguage('en'));
  const field = screen.getByLabelText(english);
  if (after) await user.type(field, after, {initialSelectionStart: 0, initialSelectionEnd: 0});
  await user.click(screen.getByRole('button', {name: 'Record'}));
  expect(screen.getByRole('alert')).toHaveTextContent(message);
  expect(requests.filter(({method}) => method === 'POST')).toEqual([]);
});

test('My profile has only the account data, and the language is in the bar', async () => {
  openApp('/profile');
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent('My profile');
  expect(within(screen.getByRole('main')).queryByText(/English|Español|Language/)).toBeNull();
  expect(within(screen.getByRole('banner')).getByRole('button', {name: 'Language: English'})).toBeVisible();
});

test('the menu marks the current language, and choosing it only closes the menu', async () => {
  const {user, requests} = openApp('/profile');
  await user.click(await screen.findByRole('button', {name: 'Language: English'}));
  expect(options().map(option => [option.textContent, option.lang, option.getAttribute('aria-current')])).toEqual([
    ['English', 'en', 'true'],
    ['Español', 'es', null],
  ]);
  await user.click(options()[0]!);
  expect(screen.queryByRole('group', {name: 'Language'})).toBeNull();
  expect(menuButton()).toHaveFocus();
  expect(requests.filter(({method}) => method === 'PUT')).toEqual([]);
});

test('the menu with the keyboard: moving chooses nothing, and Escape closes only the menu', async () => {
  const {user, requests} = openApp('/profile', {'PUT /api/session/language': undefined});
  const copilot = await screen.findByRole('button', {name: 'Copilot'});
  await user.click(copilot);
  menuButton().focus();
  await user.keyboard('{Enter}');
  expect(options()[0]).toHaveFocus();
  for (const [key, focused] of [
    ['ArrowDown', 1],
    ['ArrowDown', 0],
    ['ArrowUp', 1],
    ['ArrowUp', 0],
  ] as const) {
    await user.keyboard(`{${key}}`);
    expect(options()[focused]).toHaveFocus();
  }
  await user.keyboard('{Escape}');
  expect(screen.queryByRole('group', {name: 'Language'})).toBeNull();
  expect(menuButton()).toHaveFocus();
  expect(copilot).toHaveAttribute('aria-expanded', 'true');
  expect(requests.filter(({method}) => method === 'PUT')).toEqual([]);

  await user.keyboard(' ');
  await user.tab();
  expect(options()[1]).toHaveFocus();
  await user.keyboard('{Enter}');
  await waitFor(() => expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('Mi perfil'));
  expect(menuButton()).toHaveFocus();
});

test('with Tab past the last language the menu closes', async () => {
  const {user} = openApp('/profile');
  await user.click(await screen.findByRole('button', {name: 'Language: English'}));
  await user.tab();
  await user.tab();
  expect(screen.queryByRole('group', {name: 'Language'})).toBeNull();
});

test('a key held down opens the menu and chooses nothing', async () => {
  const {user, requests} = openApp('/profile');
  (await screen.findByRole('button', {name: 'Language: English'})).focus();
  await user.keyboard('{Enter>5/}');
  expect(options()[0]).toHaveFocus();
  await user.keyboard('{ArrowDown}');
  await user.keyboard('{Enter>5/}');
  expect(screen.queryByRole('group', {name: 'Language'})).toBeNull();
  expect(requests.filter(({method}) => method === 'PUT')).toHaveLength(1);
});

test.each([
  ['/', 3],
  ['/stock?symbol=ACME.MC', 8],
])('the charts of %s are drawn again in the other language', async (address, count) => {
  const {user} = openApp(address);
  const tabs = await screen.findAllByRole('tab');
  expect(tabs).toHaveLength(count);
  for (const tab of tabs) await user.click(tab); // those opened stay on the page
  await waitFor(() => expect(document.querySelector('.loading')).toBeNull());
  const drawn = () => new Map(vi.mocked(Plotly.react).mock.calls.map(([element, ...figure]) => [element, figure]));
  await waitFor(() => expect(drawn().size).toBe(document.querySelectorAll('.chart').length));
  expect(drawn().size).toBeGreaterThan(1);
  act(() => setLanguage('es'));
  await waitFor(() => {
    for (const [, , config] of drawn().values()) expect(config).toMatchObject({locale: 'es'});
  });
});

test('what is wrong in the form is said in the new language, and a number is not read in another way', async () => {
  const recorded = {symbol: 'TEF.MC', type: 'buy', date: '2026-12-23', shares: 10.35, price: 4};
  const {user, requests} = openApp('/', {'POST /api/transactions': recorded});
  const sent = () => requests.filter(({method}) => method === 'POST').map(({body}) => body);
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  await user.click(await screen.findByRole('button', {name: 'Record'}));
  expect(screen.getByRole('alert')).toHaveTextContent('Enter a ticker.');
  act(() => setLanguage('es'));
  expect(screen.getByRole('alert')).toHaveTextContent('Indica un ticker.');

  await user.type(screen.getByLabelText('Ticker', {selector: 'input'}), 'TEF.MC');
  await user.type(screen.getByLabelText('Acciones'), '1.234');
  act(() => setLanguage('en'));
  await user.click(screen.getByRole('button', {name: 'Record'}));
  expect(screen.getByRole('alert')).toHaveTextContent('"1.234" can be read in two ways: write 1.2340 or 1234.');
  expect(sent()).toEqual([]);

  act(() => setLanguage('es'));
  await user.clear(screen.getByLabelText('Acciones'));
  await user.type(screen.getByLabelText('Acciones'), '10,35');
  act(() => setLanguage('en'));
  await user.click(screen.getByRole('button', {name: 'Record'}));
  await waitFor(() => expect(sent()).toHaveLength(1));
  expect(sent()).toEqual([
    {symbol: 'TEF.MC', type: 'buy', date: expect.any(String) as string, shares: 10.35, price: null},
  ]);
});

test('a language chosen in another tab waits until the page is loaded again', async () => {
  let language: 'en' | 'es' = 'en';
  openApp('/profile', {'GET /api/session': () => account(language)['GET /api/session']});
  await screen.findByRole('heading', {level: 1});
  language = 'es';
  await act(() => discardKeptData());
  expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('My profile');
});

test('without choosing on the sign-in page, that of the account is not touched', async () => {
  speaks('es');
  const go = vi.fn();
  vi.stubGlobal('location', {...window.location, assign: go});
  const {user} = openApp('/', visitor);
  await user.click(await screen.findByRole('button', {name: 'Iniciar sesión con Google'}));
  expect(go).toHaveBeenCalledWith('/login');
});

test('the language chosen on the sign-in page goes with the sign-in, also if the first one failed', async () => {
  const go = vi.fn();
  vi.stubGlobal('location', {...window.location, assign: go});
  const {user, unmount} = openApp('/', visitor);
  await choose(user, 'Español');
  await user.click(screen.getByRole('button', {name: 'Iniciar sesión con Google'}));
  expect(go).toHaveBeenLastCalledWith('/login?language=es');
  unmount();
  openApp('/?sign_in=no_email', visitor);
  await user.click(await screen.findByRole('button', {name: 'Iniciar sesión con otra cuenta'}));
  expect(go).toHaveBeenLastCalledWith('/login?choose_account=true&language=es');
});

test('a choice of the sign-in page is forgotten once somebody has signed in', async () => {
  sessionStorage.setItem('language', 'es');
  openApp('/profile', account('en'));
  expect(await screen.findByRole('heading', {level: 1})).toHaveTextContent('My profile');
  expect(sessionStorage.getItem('language')).toBeNull();
});

test('a browser that does not let the page remember anything', async () => {
  vi.stubGlobal('sessionStorage', undefined);
  const go = vi.fn();
  vi.stubGlobal('location', {...window.location, assign: go});
  const {user} = openApp('/', visitor);
  await choose(user, 'Español');
  await user.click(screen.getByRole('button', {name: 'Iniciar sesión con Google'}));
  expect(go).toHaveBeenLastCalledWith('/login?language=es');
});

test('the file is in the language of the page', async () => {
  const requests = serve({'GET /api/export/csv': new Attachment('mine.csv', '')});
  await exportPortfolio('csv');
  setLanguage('es');
  await exportPortfolio('csv');
  expect(requests.map(({address}) => address)).toEqual(['/api/export/csv?language=en', '/api/export/csv?language=es']);
});
