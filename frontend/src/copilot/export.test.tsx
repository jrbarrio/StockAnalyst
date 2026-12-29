/** Exporting through the Copilot (COP-22). */
import {act, screen, waitFor, within} from '@testing-library/react';
import {expect, test} from 'vitest';
import {ApiError} from '../api/client';
import {setOutage} from '../api/outage';
import {queryClient, sessionQuery} from '../api/queries';
import {Attachment, Failure} from '../testing/app';
import {session, transactions} from '../testing/data';
import {savedFiles} from '../testing/downloads';
import {answer, openCopilot, results, step, type Use} from '../testing/copilot';

const saved = savedFiles();

const EXCEL: Use = {tool: 'export_portfolio', format: 'xlsx'};
const FILE = new Attachment('stockanalyst-2026-12-25.xlsx', 'the figures of the customer');
const card = () => screen.findByRole('group', {name: 'Download this file?'});
const button = async (name: string) => within(await card()).getByRole('button', {name});
/** After another press, once a double click could no longer reach it. */
const ready = async (name: string) => {
  await waitFor(async () => expect(await button(name)).toBeEnabled());
  return button(name);
};
const exportsIn = (used: string[]) => used.filter(request => request.includes('/api/export'));

/** A file that arrives when the test says so. */
function lateFile() {
  let arrive = () => {};
  const file = new Promise(resolve => {
    arrive = () => resolve(FILE);
  });
  return {file, arrive};
}

/** Long enough for what has arrived to be saved, if it is going to be. */
const settle = () => new Promise(resolve => setTimeout(resolve, 50));

test('the file is downloaded only with the button, once, and the model does not get it', async () => {
  const {ask, asked, used, user, log} = await openCopilot([step(EXCEL), answer('There it is.')], {
    'GET /api/export/xlsx': FILE,
  });
  await ask('My portfolio in Excel');
  const shown = await card();
  expect(shown).toHaveTextContent(/Excel.*Your whole portfolio.*isn't protected/);
  expect(await button('Download')).not.toHaveFocus();
  expect(exportsIn(used())).toEqual([]);

  await user.dblClick(await button('Download'));
  await within(log).findByText('There it is.');
  expect(exportsIn(used())).toEqual(['GET /api/export/xlsx?language=en']);
  expect(saved.map(({name}) => name)).toEqual([FILE.name]);
  expect(await saved[0]!.content.text()).toBe(FILE.content);
  expect(shown).toHaveTextContent('✓ Downloaded. Your browser has the file.');
  expect(within(shown).queryByRole('button')).toBeNull();
  expect(results(asked()[1]!)[0]).toMatch(
    /^Done. The customer pressed Download and their browser has received the file[^{}]*$/,
  );
  expect(JSON.stringify(asked())).not.toContain(FILE.content);
});

test('the card of a PDF says that it cannot be imported', async () => {
  const {ask} = await openCopilot([step({tool: 'export_portfolio', format: 'pdf'})]);
  await ask('A PDF');
  expect(await card()).toHaveTextContent(/PDF.*a report to read, which can't be imported/);
});

test('a download does not discard what the pages keep', async () => {
  const {ask, used, user, log} = await openCopilot(
    [step(EXCEL), answer('There it is.')],
    {'GET /api/export/xlsx': FILE},
    '/alerts',
  );
  const readings = () => used().filter(request => request === 'GET /api/alerts').length;
  await waitFor(() => expect(readings()).toBe(1));
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  await within(log).findByText('There it is.');
  expect(readings()).toBe(1);
});

test('Cancel downloads nothing, and the model knows', async () => {
  const {ask, asked, used, user, log} = await openCopilot([step(EXCEL), answer('All right.')]);
  await ask('My portfolio in Excel');
  await user.click(await button('Cancel'));
  await within(log).findByText('All right.');
  expect(await card()).toHaveTextContent('Cancelled. No file was downloaded.');
  expect(exportsIn(used())).toEqual([]);
  expect(results(asked()[1]!)).toEqual(['The customer declined: no file was downloaded.']);
});

test('Stop cancels the card that is waiting', async () => {
  const {ask, asked, used, user} = await openCopilot([step(EXCEL)]);
  await ask('My portfolio in Excel');
  await card();
  await user.click(screen.getByRole('button', {name: 'Stop'}));
  expect(await card()).toHaveTextContent('Cancelled. No file was downloaded.');
  expect([asked().length, exportsIn(used())]).toEqual([1, []]);
});

test('Stop also works while the file is prepared, and it is not saved if it arrives later', async () => {
  const {file, arrive} = lateFile();
  const {ask, asked, user, log} = await openCopilot([step(EXCEL), answer('Hello.')], {'GET /api/export/xlsx': file});
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  expect(await card()).toHaveTextContent('Preparing the file…');
  await user.click(screen.getByRole('button', {name: 'Stop'}));
  expect(await card()).toHaveTextContent('Cancelled. No file was downloaded.');
  arrive();
  await settle();
  expect(saved).toEqual([]);
  expect(await card()).toHaveTextContent('Cancelled. No file was downloaded.');
  expect(asked()).toHaveLength(1);

  await ask('Hello');
  await within(log).findByText('Hello.');
  expect(asked()[1]!.messages.map(({text}) => text)).toEqual(['Hello']);
});

test('a file that arrives when nobody is signed in any more is not saved', async () => {
  const {file, arrive} = lateFile();
  let signedIn = true;
  const {ask, user} = await openCopilot([step(EXCEL)], {
    'GET /api/export/xlsx': file,
    'GET /api/session': () => (signedIn ? session : {...session, customer: null}),
  });
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  signedIn = false;
  await queryClient.invalidateQueries({queryKey: sessionQuery.queryKey});
  await waitFor(() => expect(screen.queryByRole('region', {name: 'Copilot'})).toBeNull());
  arrive();
  await settle();
  expect(saved).toEqual([]);
});

test('without transactions there is no card, and the model is told why', async () => {
  const {ask, asked, used, log} = await openCopilot([step(EXCEL), answer('You have none.')], {
    'GET /api/transactions': [],
  });
  await ask('My portfolio in Excel');
  await within(log).findByText('You have none.');
  expect(within(log).getByText('Portfolio as a file, Excel (failed)')).toBeVisible();
  expect(within(log).queryByRole('group')).toBeNull();
  expect(exportsIn(used())).toEqual([]);
  expect(results(asked()[1]!)).toEqual(['There are no transactions to export.']);
});

// --- What goes wrong -----------------------------------------------------------------

const failure = (status: number, code: string, message: string) => () => new Failure(status, {code, message});
const cutOff = () =>
  new Response(new ReadableStream({start: stream => stream.error(new TypeError('connection lost'))}));
const noAnswer = () => Promise.reject(new TypeError('Failed to fetch'));
const outage = () => screen.findByRole('button', {name: 'Try again'}); // of the page

test.each<[string, () => unknown, string, boolean]>([
  ['busy', failure(503, 'files_busy', 'The app is busy.'), 'The app is busy.', false],
  ['no answer', noAnswer, 'The app does not answer.', true],
  ['cut off halfway', cutOff, 'The app does not answer.', true],
  ['no database', failure(503, 'storage_unavailable', 'No database.'), 'No database.', true],
])('after a failure that can pass, the same card downloads it: %s', async (_, reply, message, stopsPage) => {
  const answers = [reply, () => FILE];
  const {ask, asked, used, user, log} = await openCopilot([step(EXCEL), answer('There it is.')], {
    'GET /api/export/xlsx': () => answers.shift()!(),
  });
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  expect(await within(await card()).findByRole('alert')).toHaveTextContent(message);
  expect(saved).toEqual([]);
  expect(asked()).toHaveLength(1);
  if (stopsPage) {
    await user.click(await outage());
    expect(await screen.findByRole('heading', {name: 'My profile'})).toBeVisible();
  }

  await user.click(await ready('Download'));
  await within(log).findByText('There it is.');
  expect(within(await card()).queryByRole('alert')).toBeNull();
  expect(saved).toHaveLength(1);
  expect(exportsIn(used())).toHaveLength(2);
  expect(results(asked()[1]!)[0]).toMatch(/^Done./);
});

test.each(['Cancel', 'Stop'])('after a failure that can pass, %s ends it', async name => {
  const {ask, used, user} = await openCopilot([step(EXCEL), answer('All right.')], {
    'GET /api/export/xlsx': failure(503, 'files_busy', 'The app is busy.'),
  });
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  await within(await card()).findByRole('alert');
  await ready('Cancel');
  await user.click(screen.getByRole('button', {name}));
  await waitFor(() => expect(screen.queryByRole('button', {name: 'Stop'})).toBeNull());
  expect(await card()).toHaveTextContent('Cancelled. No file was downloaded.');
  expect(await card()).not.toHaveTextContent('busy');
  expect(exportsIn(used())).toHaveLength(1);
});

test.each([
  ['a missing rate', 409, 'exchange_rate_not_loaded', 'The exchange rate CHFEUR=X is missing.'],
  ['nothing to export any more', 422, 'invalid_input', 'There are no transactions to export.'],
  ['a defect', 500, 'internal', 'Something went wrong.'],
])('after a failure that would happen again there is no Download: %s', async (_, status, code, message) => {
  const {ask, asked, used, user, log} = await openCopilot([step(EXCEL), answer('It failed.')], {
    'GET /api/export/xlsx': failure(status, code, message),
  });
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  await within(log).findByText('It failed.');
  expect(within(await card()).getByRole('alert')).toHaveTextContent(message);
  expect(within(await card()).queryByRole('button')).toBeNull();
  expect(results(asked()[1]!)).toEqual([`It failed: ${message}`]);
  expect(exportsIn(used())).toHaveLength(1);
  expect(saved).toEqual([]);
});

test('if another account has signed in, the page has to be reloaded', async () => {
  const {ask, asked, user} = await openCopilot([step(EXCEL)], {
    'GET /api/export/xlsx': failure(409, 'customer_changed', 'Another account has signed in.'),
  });
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  expect(await screen.findByRole('button', {name: 'Reload'})).toBeVisible();
  expect(within(await card()).queryByRole('button')).toBeNull();
  expect(screen.queryByRole('button', {name: /Try again|Stop/})).toBeNull();
  expect(asked()).toHaveLength(1);
});

test('if the session has ended, the page asks to sign in', async () => {
  let signedIn = true;
  const {ask, user} = await openCopilot([step(EXCEL)], {
    'GET /api/session': () => (signedIn ? session : {...session, customer: null}),
    'GET /api/export/xlsx': () => {
      signedIn = false;
      return new Failure(401, {code: 'not_signed_in', message: 'Sign in to continue.'});
    },
  });
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  expect(await screen.findByRole('button', {name: 'Sign in with Google'})).toBeVisible();
  expect(saved).toEqual([]);
});

test('transactions deleted while the card waits: the page shows that there are none', async () => {
  let recorded: unknown[] = transactions;
  const {ask, user, log} = await openCopilot(
    [step(EXCEL), answer('You have none now.')],
    {
      'GET /api/transactions': () => recorded,
      'GET /api/export/xlsx': failure(422, 'invalid_input', 'There are no transactions to export.'),
    },
    '/',
  );
  await user.click(await screen.findByRole('tab', {name: 'Transactions'}));
  await screen.findByRole('group', {name: 'Export'});
  await ask('My portfolio in Excel');
  await card();
  recorded = []; // in another tab
  await user.click(await button('Download'));
  await within(log).findByText('You have none now.');
  expect(await screen.findByText('No transactions yet.')).toBeVisible();
  expect(await card()).toHaveTextContent('There are no transactions to export.');
});

test('Try again of the model does not download the file twice', async () => {
  const busy = new Failure(502, {code: 'copilot_unavailable', message: 'Busy.'});
  const {ask, used, user, log} = await openCopilot([step(EXCEL), busy, answer('There it is.')], {
    'GET /api/export/xlsx': FILE,
  });
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  await user.click(await screen.findByRole('button', {name: 'Try again'}));
  await within(log).findByText('There it is.');
  expect(exportsIn(used())).toHaveLength(1);
  expect(saved).toHaveLength(1);
});

test('the next question says that the file was downloaded, though its question got no answer', async () => {
  const {ask, asked, user, log} = await openCopilot([step(EXCEL), () => new Promise(() => {}), answer('Yes.')], {
    'GET /api/export/xlsx': FILE,
  });
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  await waitFor(() => expect(asked()).toHaveLength(2));
  await user.click(screen.getByRole('button', {name: 'Stop'}));
  expect(await card()).toHaveTextContent('✓ Downloaded');
  await ask('Do I have it?');
  await within(log).findByText('Yes.');
  expect(asked()[2]!.messages.map(({text}) => text)).toEqual([
    'My portfolio in Excel',
    expect.stringContaining('this file was handed to their browser'),
    'Do I have it?',
  ]);
});

test('a double click does not answer the next card, nor the same one when it waits again', async () => {
  const sale: Use = {tool: 'record_transaction', symbol: 'FLAT.MC', type: 'sell', date: '2026-12-01', shares: 1};
  const answers = [failure(503, 'files_busy', 'The app is busy.'), () => FILE];
  const {ask, used, user} = await openCopilot([step(EXCEL, sale)], {
    'GET /api/export/xlsx': () => answers.shift()!(),
  });
  await ask('My portfolio in Excel, and sell one');
  await user.click(await button('Download'));
  await within(await card()).findByRole('alert');
  await user.click(await button('Download'));
  await user.click(await button('Cancel'));
  expect(exportsIn(used())).toHaveLength(1);

  await user.click(await ready('Download'));
  const next = within(await screen.findByRole('group', {name: 'Record this transaction?'}));
  await user.click(next.getByRole('button', {name: 'Confirm'}));
  expect(next.getByRole('button', {name: 'Confirm'})).toBeDisabled();
  expect(used()).not.toContain('POST /api/transactions');
  await waitFor(() => expect(next.getByRole('button', {name: 'Confirm'})).toBeEnabled());
});

test('a file that arrives after another account has signed in is not saved', async () => {
  const {file, arrive} = lateFile();
  const {ask, user} = await openCopilot([step(EXCEL)], {'GET /api/export/xlsx': file});
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  act(() => setOutage(new ApiError('customer_changed', () => 'Another account has signed in.'))); // noticed by the page
  arrive();
  expect(await within(await card()).findByRole('alert')).toHaveTextContent('Another account has signed in.');
  expect(saved).toEqual([]);
});

test('if the browser cannot take the file, the card and the model say that it failed', async () => {
  const {ask, asked, user, log} = await openCopilot([step(EXCEL), answer('It failed.')], {
    'GET /api/export/xlsx': FILE,
  });
  URL.createObjectURL = () => {
    throw new TypeError('internals of the browser');
  };
  await ask('My portfolio in Excel');
  await user.click(await button('Download'));
  await within(log).findByText('It failed.');
  expect(within(await card()).getByRole('alert')).toHaveTextContent('Something went wrong.');
  expect(results(asked()[1]!)).toEqual(['It failed: Something went wrong.']);
});
