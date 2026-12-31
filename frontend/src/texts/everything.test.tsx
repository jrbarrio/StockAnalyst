/** Draws the app in a made-up language, whose texts are all between ⟦ and ⟧: a word outside them that isn't in what the API
 * answers was written somewhere else, and nobody would translate it. */
import {act, fireEvent, screen, within} from '@testing-library/react';
import Plotly from 'plotly.js-finance-dist-min';
import {expect, test, vi} from 'vitest';
import {openApp} from '../testing/app';
import {answers} from '../testing/data';
import type * as Module from './index';

const marked = vi.hoisted(() => ({texts: undefined as unknown}));
vi.mock('./index', async importOriginal => {
  const original = await importOriginal<typeof Module>();
  marked.texts = mark(original.t());
  return {...original, t: () => marked.texts};
});

function mark(value: unknown): unknown {
  if (typeof value === 'string') return `⟦${value}⟧`;
  if (typeof value === 'function')
    return (...values: unknown[]) => `⟦${(value as (...v: unknown[]) => string)(...values)}⟧`;
  return Object.fromEntries(Object.entries(value as object).map(([name, inside]) => [name, mark(inside)]));
}

function keysOf(value: unknown): string[] {
  if (typeof value !== 'object') return [];
  return Object.entries(value as object).flatMap(([name, inside]) => [name, ...keysOf(inside)]);
}

// The same in every language.
const NAMES = 'StockAnalyst Copilot SMA RSI EMA ADX Bollinger CSV Excel PDF EUR FLAT MC English Español EN ES';
const DATE = /\b(\d{2} )?(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)( \d{4})?\b/g;
const TEXT_ATTRIBUTES = ['aria-label', 'title', 'placeholder'];
const CHART_TEXTS = ['name', 'hovertemplate', 'text'];

const words = (text: string) => text.match(/\p{L}{2,}/gu) ?? [];

/** The words outside the marks. A text can be inside another. */
function unmarked(text: string) {
  let left = text,
    before;
  do {
    before = left;
    left = left.replace(/⟦[^⟦⟧]*⟧/g, ' ');
  } while (left !== before);
  return words(left.replace(DATE, ' ').replace(/<extra><\/extra>|%\{[^}]*\}/g, ' '));
}

function textsOn(root: Element) {
  const elements = [root, ...root.querySelectorAll('*')].filter(element => !element.matches('p *, [lang=en]')); // in English: what Yahoo gives
  const attributes = elements.flatMap(element => TEXT_ATTRIBUTES.map(name => element.getAttribute(name) ?? ''));
  return [...elements.map(ownText), ...attributes];
}

/** What is written directly in an element, or all of a paragraph: the terms in bold and the commands are part of it. */
function ownText(element: Element) {
  if (element.matches('p')) return element.textContent;
  return [...element.childNodes]
    .filter(node => node.nodeType === Node.TEXT_NODE)
    .map(node => node.textContent)
    .join('');
}

function helps() {
  return screen.queryAllByRole('button', {name: '⟦Help⟧'}).flatMap(button => {
    fireEvent.focus(button);
    const texts = textsOn(screen.getByRole('tooltip'));
    fireEvent.blur(button);
    return texts;
  });
}

function charted() {
  return vi.mocked(Plotly.react).mock.calls.flatMap(([, traces, layout]) => {
    const axes = Object.values(layout as object).map(axis => axis?.title?.text ?? '');
    return [
      ...(traces as Record<string, unknown>[]).flatMap(trace => CHART_TEXTS.map(name => trace[name] ?? '')),
      ...axes,
    ].map(String);
  });
}

function expectEverythingMarked() {
  const known = new Set(words(`${JSON.stringify(answers)} ${NAMES}`));
  for (const key of keysOf(marked.texts)) known.delete(key); // such as overbought: they have a text of their own
  const texts = [...textsOn(document.body), ...helps(), ...charted()];
  expect(texts.length).toBeGreaterThan(3);
  expect(texts.flatMap(unmarked).filter(word => !known.has(word))).toEqual([]);
}

async function loaded() {
  await vi.waitFor(() => expect(document.querySelector('[aria-busy="false"]')).not.toBeNull());
  await act(async () => {
    await new Promise(resolve => setTimeout(resolve, 20));
  });
}

test.each(['/alerts', '/profile', '/stock?symbol=FLAT.MC'])('%s', async address => {
  openApp(address);
  await loaded();
  expectEverythingMarked();
});

test.each([
  ['/', 3],
  ['/stock?symbol=ACME.MC', 8],
])(
  'every tab of %s, with its sections open and each of its choices',
  async (address, count) => {
    const {user} = openApp(address);
    await loaded();
    const tabs = screen.getAllByRole('tab');
    expect(tabs).toHaveLength(count);
    for (const tab of tabs) {
      await user.click(tab);
      await loaded();
      const panel = within(screen.getByRole('tabpanel'));
      for (const section of screen.getByRole('tabpanel').querySelectorAll('summary')) await user.click(section);
      for (const choice of panel.queryAllByRole('radio')) {
        await user.click(choice);
        await loaded();
        expectEverythingMarked();
      }
      expectEverythingMarked();
    }
  },
  20_000,
); // it draws dozens of pages, and the other checks run at the same time

test('the menu of Export', async () => {
  const {user} = openApp('/');
  await loaded();
  const button = screen.getByRole('button', {name: '⟦Export⟧'});
  await user.click(button);
  expect(screen.getByRole('group', {name: '⟦Export⟧'})).toBeVisible();
  expectEverythingMarked();
});

test('the menu of the account', async () => {
  const {user} = openApp('/');
  await loaded();
  await user.click(screen.getByRole('button', {name: /Account: /}));
  expect(screen.getByRole('group', {name: '⟦Account⟧'})).toBeVisible();
  expectEverythingMarked();
});

test.each(['no_email', 'no_database', 'failed'])('signing in, rejected because of %s', async reason => {
  openApp(`/?sign_in=${reason}`, {
    'GET /api/session': {sign_in_configured: true, copilot_configured: true, customer: null},
  });
  await loaded();
  expectEverythingMarked();
});

test('without anything yet', async () => {
  const nothing = {
    'GET /api/session': {...(answers['GET /api/session'] as object), copilot_configured: false},
    'GET /api/watchlist': [],
    'GET /api/portfolio': null,
    'GET /api/transactions': [],
    'GET /api/alerts': {alerts: [], totals: {all_met: 0, entry_signals: 0, checked: 0}},
  };
  for (const address of ['/stock', '/alerts']) {
    const {unmount} = openApp(address, nothing);
    await loaded();
    expectEverythingMarked();
    unmount();
  }
  const {user} = openApp('/', nothing);
  for (const tab of await screen.findAllByRole('tab')) {
    await user.click(tab);
    await loaded();
    expectEverythingMarked();
  }
});
