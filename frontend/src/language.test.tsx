import {act, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, test, vi} from 'vitest';
import {discardKeptData, exportPortfolio} from './api/queries';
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
  await user.click(await screen.findByRole('radio', {name: 'Español'}));
  await user.click(screen.getByRole('radio', {name: 'Español'}));
  expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('My profile');
  expect(screen.getByRole('radio', {name: 'Español'})).toBeChecked(); // the one that is being saved
  await act(async () => save(undefined));
  await waitFor(() => expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('Mi perfil'));
  expect(screen.getByRole('radio', {name: 'Español'})).toBeChecked();
  expect(requests.filter(({method}) => method === 'PUT').map(({body}) => body)).toEqual([{language: 'es'}]);
});

test('of two languages chosen in a row, the last one stays', async () => {
  const saves: ((saved: undefined) => void)[] = [];
  const {user, requests} = openApp('/profile', {
    'PUT /api/session/language': () => new Promise(resolve => saves.push(resolve)),
  });
  await user.click(await screen.findByRole('radio', {name: 'Español'}));
  await user.click(screen.getByRole('radio', {name: 'English'}));
  expect(saves).toHaveLength(1); // the second waits for the first one, so it can't arrive before
  await act(async () => saves[0]!(undefined));
  await waitFor(() => expect(saves).toHaveLength(2));
  await act(async () => saves[1]!(undefined));
  await waitFor(() => expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('My profile'));
  expect(screen.getByRole('radio', {name: 'English'})).toBeChecked();
  expect(requests.filter(({method}) => method === 'PUT').map(({body}) => body)).toEqual([
    {language: 'es'},
    {language: 'en'},
  ]);
});

test('a language that is not saved leaves the page as it was, and can be chosen again', async () => {
  const answers = [new Failure(500, {code: 'internal', message: 'It failed.'}), undefined];
  const {user} = openApp('/profile', {'PUT /api/session/language': () => answers.shift()});
  await user.click(await screen.findByRole('radio', {name: 'Español'}));
  expect(await screen.findByText('It failed.')).toBeVisible();
  expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('My profile');
  await user.click(screen.getByRole('radio', {name: 'Español'}));
  await waitFor(() => expect(screen.getByRole('heading', {level: 1})).toHaveTextContent('Mi perfil'));
  expect(screen.queryByText('It failed.')).toBeNull();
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
  await user.click(await screen.findByRole('radio', {name: 'Español'}));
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
  await user.click(await screen.findByRole('radio', {name: 'Español'}));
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
