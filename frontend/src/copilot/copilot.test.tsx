import {screen, waitFor, within} from '@testing-library/react';
import {expect, test, vi} from 'vitest';
import {type Schemas} from '../api/client';
import {discardKeptData, queryClient} from '../api/queries';
import {Failure, openApp} from '../testing/app';
import {customer, news, prices, session, transactions, watchlist} from '../testing/data';
import {thinned} from './tools';

type Use = NonNullable<Schemas['CheckedCall']['use']>;
type Body = Schemas['Conversation'];

let calls = 0;

function call(use: Use): Schemas['CheckedCall'] {
  return {id: `c${++calls}`, name: use.tool, arguments: JSON.stringify(use), use, problem: null};
}

const step = (...uses: Use[]) => ({text: '', calls: uses.map(call)});
const answer = (text: string) => ({text, calls: []});

/** The app with the Copilot open, which gets these steps in turn. A function can wait before giving its own. */
async function openCopilot(steps: unknown[], changes: Record<string, unknown> = {}, address = '/profile') {
  const {requests, user} = openApp(address, changes);
  const api = globalThis.fetch;
  vi.stubGlobal('fetch', async (target: string, options: RequestInit) => {
    const response = await api(target, options as never);
    if (target !== '/api/copilot') return response;
    let next = steps.shift();
    if (typeof next === 'function') next = await next(options);
    if (next instanceof Failure) return Response.json(next.content, {status: next.status});
    return Response.json(next);
  });
  await user.click(await screen.findByRole('button', {name: 'Copilot'}));
  const asked = () => requests.filter(({address: to}) => to === '/api/copilot').map(({body}) => body as Body);
  const ask = (text: string) => user.type(screen.getByRole('textbox', {name: 'Question'}), `${text}{Enter}`);
  const used = () => requests.map(({method, address: to}) => `${method} ${to}`);
  return {user, ask, asked, used, log: screen.getByRole('log')};
}

const results = (body: Body) => body.messages.filter(({role}) => role === 'tool').map(({text}) => text);

test('it uses the tools the model asks for, and shows them with the answer', async () => {
  const {ask, asked, used, log} = await openCopilot([
    step({tool: 'get_portfolio', period: '1mo'}, {tool: 'get_news', symbol: 'ACME.MC'}),
    step({tool: 'list_followed_tickers'}),
    answer('It went up by 150 EUR.'),
  ]);
  await ask('How is it going?');
  expect(await within(log).findByText('It went up by 150 EUR.')).toBeVisible();
  expect(log).toHaveTextContent(/Portfolio, 1M.*News of ACME.MC.*Followed tickers/);
  expect(used()).toContain('GET /api/portfolio?period=1mo');

  expect(asked()).toHaveLength(3);
  expect(asked()[0]).toEqual({messages: [{role: 'user', text: 'How is it going?'}], page: 'profile'});
  expect(asked()[2]!.messages.map(({role}) => role)).toEqual([
    'user',
    'assistant',
    'tool',
    'tool',
    'assistant',
    'tool',
  ]);
  expect(results(asked()[2]!)[0]).toContain('"period_gain":150');
});

test('the next question goes with the earlier texts, but not with what the tools gave', async () => {
  const {ask, asked, log} = await openCopilot([step({tool: 'get_alerts'}), answer('One alert.'), answer('Yes.')]);
  await ask('Any alerts?');
  await within(log).findByText('One alert.');
  await ask('Really?');
  await within(log).findByText('Yes.');
  expect(asked()[2]!.messages).toEqual([
    {role: 'user', text: 'Any alerts?'},
    {role: 'assistant', text: 'One alert.', calls: []},
    {role: 'user', text: 'Really?'},
  ]);
});

test('"this ticker" is the one that the page shows', async () => {
  const {ask, asked, log} = await openCopilot([answer('A.'), answer('B.')], {}, '/stock?symbol=ACME.MC');
  await screen.findByRole('heading', {name: 'Acme Iberia, S.A.'});
  await ask('How is this ticker?');
  await within(log).findByText('A.');
  expect(asked()[0]).toMatchObject({page: 'tickers', symbol: 'ACME.MC'});
});

test('a ticker whose symbol the Copilot does not accept is not mentioned', async () => {
  const odd = [{...watchlist[0], symbol: 'A/B'}];
  const {ask, asked, log} = await openCopilot([answer('A.')], {'GET /api/watchlist': odd}, '/stock');
  await screen.findByRole('button', {name: 'Copilot'});
  await ask('How is it?');
  await within(log).findByText('A.');
  expect(asked()[0]).toEqual({messages: [{role: 'user', text: 'How is it?'}], page: 'tickers'});
});

test('it gives up after 8 requests to the model', async () => {
  const {ask, asked, log} = await openCopilot(Array.from({length: 20}, () => step({tool: 'get_alerts'})));
  await ask('Go on for ever');
  expect(await within(log).findByRole('alert')).toHaveTextContent('too many steps');
  expect(asked()).toHaveLength(8);
  expect(within(log).getAllByText('Alerts')).toHaveLength(7);
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
});

test('the model is told why a tool failed, or what was wrong with its arguments', async () => {
  const wrong = {id: 'w', name: 'get_news', arguments: '{}', use: null, problem: 'Wrong arguments. symbol: missing'};
  const {ask, asked, log} = await openCopilot(
    [{text: '', calls: [wrong, call({tool: 'get_ticker', symbol: 'NOPE'})]}, answer('I do not know it.')],
    {'GET /api/tickers/NOPE': new Failure(404, {code: 'ticker_not_found', message: 'No data found for "NOPE".'})},
  );
  await ask('How is NOPE?');
  await within(log).findByText('I do not know it.');
  expect(results(asked()[1]!)).toEqual([wrong.problem, 'It failed: No data found for "NOPE".']);
  expect(within(log).getAllByText(/\(failed\)/)).toHaveLength(2);
});

test('Stop ends the wait, and what arrives later is ignored', async () => {
  let arrive: (step: unknown) => void = () => {};
  const late = () => new Promise(resolve => (arrive = resolve));
  const {ask, asked, user, log} = await openCopilot([late, answer('Second.')]);
  await ask('Slow one');
  expect(screen.getByRole('button', {name: 'Send'})).toBeDisabled();
  await ask('Impatient');
  expect(asked()).toHaveLength(1);
  await user.click(screen.getByRole('button', {name: 'Stop'}));
  expect(within(log).getByText('Stopped.')).toBeVisible();
  arrive(answer('Too late.'));
  await user.click(screen.getByRole('button', {name: 'Send'}));
  await within(log).findByText('Second.');
  expect(within(log).queryByText('Too late.')).toBeNull();
  expect(screen.queryByRole('heading', {name: 'My profile'})).toBeVisible(); // stopping is not an outage
});

test.each([
  ['copilot_limit', 429, 'The limit has been reached. Try again after 00:01 UTC.'],
  ['copilot_unavailable', 502, 'The AI models are busy.'],
  ['internal', 500, 'Something went wrong.'],
])('after the error %s, Try again repeats only the last request', async (code, status, message) => {
  const {ask, asked, used, user, log} = await openCopilot([
    step({tool: 'get_portfolio', period: '1y'}),
    new Failure(status, {code, message}),
    answer('Here it is.'),
  ]);
  await ask('How is it going?');
  expect(await within(log).findByRole('alert')).toHaveTextContent(message);
  await user.click(screen.getByRole('button', {name: 'Try again'}));
  await within(log).findByText('Here it is.');
  expect(within(log).queryByRole('alert')).toBeNull();
  expect(asked()[2]).toEqual(asked()[1]);
  expect(used().filter(request => request.includes('/api/portfolio'))).toHaveLength(1);
});

test('an answer cut off halfway can be asked for again', async () => {
  const {ask, user, log} = await openCopilot([answer('Here it is.')]);
  const api = globalThis.fetch;
  let cut = true;
  vi.stubGlobal('fetch', async (address: string, options: RequestInit) => {
    if (address !== '/api/copilot' || !cut) return api(address, options);
    cut = false;
    return new Response('{"text": "Here');
  });
  await ask('How is it going?');
  expect(await within(log).findByRole('alert')).toHaveTextContent('The app does not answer.');
  const panel = within(screen.getByRole('region', {name: 'Copilot'}));
  await user.click(panel.getByRole('button', {name: 'Try again'}));
  expect(await within(log).findByText('Here it is.')).toBeVisible();
});

test('data cut off halfway is an outage, not an absence of data', async () => {
  const {ask, asked, log} = await openCopilot([step({tool: 'get_alerts'})]);
  const api = globalThis.fetch;
  vi.stubGlobal('fetch', (address: string, options: RequestInit) =>
    address === '/api/alerts' ? Promise.resolve(new Response('{"alerts": [')) : api(address, options),
  );
  await ask('Any alerts?');
  expect(await within(log).findByRole('alert')).toHaveTextContent('The app does not answer.');
  expect(asked()).toHaveLength(1);
});

test.each([
  ['copilot_rejected', 422],
  ['copilot_spent', 503],
  ['copilot_not_configured', 503],
  ['invalid_input', 422],
])('after the error %s there is no Try again, and another question can be asked', async (code, status) => {
  const rejected = new Failure(status, {code, message: 'This is too long.'});
  const {ask, asked, log} = await openCopilot([step({tool: 'get_alerts'}), rejected, answer('Here it is.')]);
  await ask('Everything');
  expect(await within(log).findByRole('alert')).toHaveTextContent('This is too long.');
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
  await ask('Something simpler');
  await within(log).findByText('Here it is.');
  expect(asked()[2]!.messages).toHaveLength(1);
});

test('after another account signs in, the page has to be reloaded: there is no Try again', async () => {
  const changed = new Failure(409, {code: 'customer_changed', message: 'Another account has signed in.'});
  const {ask, log} = await openCopilot([changed]);
  await ask('How is it going?');
  expect(await within(log).findByRole('alert')).toHaveTextContent('Another account has signed in.');
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
  expect(screen.getByRole('button', {name: 'Reload'})).toBeVisible();
});

test('an outage while looking something up stops the page and the conversation', async () => {
  const outage = new Failure(503, {code: 'storage_unavailable', message: 'Could not connect to the database.'});
  const {ask, asked, log} = await openCopilot([step({tool: 'get_alerts'})], {'GET /api/alerts': outage});
  await ask('Any alerts?');
  expect(await within(log).findByRole('alert')).toHaveTextContent('Could not connect to the database.');
  expect(screen.queryByRole('heading', {name: 'My profile'})).toBeNull();
  expect(screen.queryByRole('button', {name: 'Stop'})).toBeNull();
  expect(asked()).toHaveLength(1);
});

test('a lookup that ends after Stop stays as failed', async () => {
  const {ask, user, log} = await openCopilot([step({tool: 'get_alerts'})]);
  const api = globalThis.fetch;
  let arrive = () => {};
  vi.stubGlobal('fetch', async (address: string, options: RequestInit) => {
    if (address === '/api/alerts') await new Promise<void>(resolve => (arrive = resolve));
    return api(address, options);
  });
  await ask('Any alerts?');
  await within(log).findByText('Alerts');
  await user.click(screen.getByRole('button', {name: 'Stop'}));
  arrive();
  await waitFor(() => expect(queryClient.isFetching()).toBe(0));
  expect(within(log).getByText('Alerts (failed)')).toBeVisible();
});

test('the answer is text, whatever it looks like', async () => {
  const text =
    '<img src="https://evil.example/x.png"> **bold** ![x](https://evil.example) [link](https://evil.example)';
  const {ask, log} = await openCopilot([answer(text)]);
  await ask('Show me');
  expect(await within(log).findByText(text)).toBeVisible();
  expect(log.querySelector('img, a, strong')).toBeNull();
});

test('without a key it says how to configure it', async () => {
  openApp('/profile', {'GET /api/session': {...session, copilot_configured: false}}).user.click(
    await screen.findByRole('button', {name: 'Copilot'}),
  );
  const panel = await screen.findByRole('region', {name: 'Copilot'});
  expect(panel).toHaveTextContent('OPENROUTER_API_KEY');
  expect(within(panel).queryByRole('textbox')).toBeNull();
  await waitFor(() => expect(within(panel).getByRole('button', {name: 'Close Copilot'})).toHaveFocus());
});

const READING: Use[] = [
  {tool: 'get_portfolio', period: '1mo'},
  {tool: 'list_transactions', symbol: 'FLAT.MC'},
  {tool: 'list_transactions'},
  {tool: 'get_dividends', symbol: 'DIVI.MC'},
  {tool: 'get_dividends'},
  {tool: 'get_expected_dividends', group_by: 'month'},
  {tool: 'get_alerts', symbol: 'VALUE.MC'},
  {tool: 'list_followed_tickers'},
  {tool: 'get_ticker', symbol: 'ACME.MC'},
  {tool: 'get_prices', symbol: 'ACME.MC', period: '1y'},
];
const MORE_READING: Use[] = [
  {tool: 'get_technical_analysis', symbol: 'ACME.MC'},
  {tool: 'get_indicators', symbol: 'ACME.MC', period: '1y'},
  {tool: 'get_statement', symbol: 'ACME.MC', statement: 'income_stmt', frequency: 'annual'},
  {tool: 'get_ticker_dividends', symbol: 'ACME.MC'},
  {tool: 'get_analysts', symbol: 'ACME.MC'},
  {tool: 'get_holders', symbol: 'ACME.MC'},
  {tool: 'get_news', symbol: 'ACME.MC'},
];

test('every tool works, and nothing sent says who the customer is', async () => {
  const {ask, asked, log} = await openCopilot([step(...READING), step(...MORE_READING), answer('Done.')]);
  await ask('Everything');
  await within(log).findByText('Done.');
  expect(within(log).queryByText(/failed/)).toBeNull();
  const sent = JSON.stringify(asked());
  expect(sent).not.toContain(customer.name);
  expect(sent).not.toContain(customer.email);

  const [portfolio, ofFlat, all, ofDivi, , , alerts, , , ofAcme] = results(asked()[2]!).map(text => JSON.parse(text));
  expect(portfolio.chart).not.toHaveProperty('stocks');
  expect([ofFlat.length, all.length]).toEqual([2, 3]);
  expect(ofDivi.payments).toHaveLength(1);
  expect(ofDivi).not.toHaveProperty('figures'); // those of all the stocks
  expect(alerts).toHaveLength(1);
  expect(ofAcme.close).toEqual(prices.close);
  expect(ofAcme).not.toHaveProperty('averages');
  expect(sent).toContain(news[0]!.title);
  expect(sent).not.toContain(news[0]!.url);
});

test('data that is missing or too long is replaced with an explanation', async () => {
  const many = Array.from({length: 2000}, () => ({...watchlist[0]}));
  const {ask, asked, log} = await openCopilot(
    [step({tool: 'get_portfolio', period: '1y'}, {tool: 'list_followed_tickers'}), answer('Done.')],
    {'GET /api/portfolio': null, 'GET /api/watchlist': many},
  );
  await ask('Everything');
  await within(log).findByText('Done.');
  expect(results(asked()[1]!)).toEqual(['There is no data.', expect.stringContaining('too much data')]);
});

test('a conversation never grows more than the API accepts', async () => {
  const large = Array.from({length: 400}, (_, n) => ({...watchlist[0], symbol: `S${n}`, name: 'a'.repeat(30)}));
  const five = () => step(...Array.from({length: 5}, () => ({tool: 'list_followed_tickers'}) as const));
  const {ask, asked, log} = await openCopilot([five(), five(), answer('Done.')], {'GET /api/watchlist': large});
  await ask('Everything');
  await within(log).findByText('Done.');
  expect(JSON.stringify(results(asked()[2]!)).length).toBeLessThan(300_000);
  expect(results(asked()[2]!).at(-1)).toContain('no room for more data');
});

test('the model knows that a change was made even without room for more data', async () => {
  const wordy = {...step({tool: 'list_followed_tickers'}, BUY), text: 'a'.repeat(231_000)};
  const {ask, asked, user, log} = await openCopilot([wordy, answer('Recorded.')], {'POST /api/transactions': RECORDED});
  await ask('Buy');
  await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
  await within(log).findByText('Recorded.');
  expect(results(asked()[1]!)).toEqual([
    expect.stringContaining('no room for more data'),
    expect.stringContaining('the change is made'),
  ]);
});

test('long series are thinned, keeping the first and the last date', () => {
  const dates = Array.from({length: 523}, (_, n) => `day ${n}`);
  const {note, ...series} = thinned({dates, close: dates.map((_, n) => n)});
  expect(note).toContain('60 of the 523');
  expect(series.dates).toHaveLength(60);
  expect(new Set(series.dates).size).toBe(60);
  expect([series.dates[0], series.dates.at(-1)]).toEqual(['day 0', 'day 522']);
  expect(series.dates.map(day => Number(day.slice(4)))).toEqual(series.close);
  const short = {dates: dates.slice(0, 60), close: dates.slice(0, 60)};
  expect(thinned(short)).toBe(short);
});

// --- Changes ------------------------------------------------------------------------

const BUY: Use = {tool: 'record_transaction', symbol: 'FLAT.MC', type: 'buy', date: '2026-12-01', shares: 123456789.5};
const RECORDED = {id: 9, symbol: 'FLAT.MC', type: 'buy', date: '2026-12-01', shares: 123456789.5, price: 11};
const SCRIP: Use = {tool: 'set_dividend_kind', symbol: 'DIVI.MC', ex_date: '2026-07-27', kind: 'scrip'};
const card = (name: RegExp | string = 'Record this transaction?') => screen.findByRole('group', {name});
const changesIn = (used: string[]) => used.filter(request => !/^GET|copilot/.test(request));

test('a purchase is recorded only after confirming it, and once with a double click', async () => {
  const {ask, asked, used, user, log} = await openCopilot([step(BUY), answer('Recorded.')], {
    'POST /api/transactions': RECORDED,
  });
  await ask('Buy');
  const shown = await card();
  expect(shown).toHaveTextContent(/Buy.*FLAT.MC.*123,456,789.5.*That day's close.*2026-12-01/);
  expect(shown).not.toHaveTextContent("You don't follow");
  const confirm = within(shown).getByRole('button', {name: 'Confirm'});
  expect(confirm).not.toHaveFocus();
  await ask('Something else');
  expect(asked()).toHaveLength(1);
  expect(changesIn(used())).toEqual([]);

  await user.dblClick(confirm);
  await within(log).findByText('Recorded.');
  expect(changesIn(used())).toEqual(['POST /api/transactions']);
  expect(within(shown).getByText('✓ Done')).toBeVisible();
  expect(results(asked()[1]!)[0]).toContain('"price":11');
});

test.each([
  [100000000.1, 0, '100,000,000.1', '0'],
  [0.00000001, 1200, '0.00000001', '1,200'],
  [0.0000009, 1234567.12345678, '0.0000009', '1,234,567.12345678'],
  [1e12, 0.5, '1,000,000,000,000', '0.5'],
])('the card shows %d shares at %d as they are stored', async (shares, price, shownShares, shownPrice) => {
  const {ask} = await openCopilot([step({...BUY, shares, price})]);
  await ask('Buy');
  const shown = within(await card());
  expect(shown.getByText(shownShares)).toBeVisible();
  expect(shown.getByText(`${shownPrice}, in the ticker's currency`)).toBeVisible();
});

const split = transactions.find(({type}) => type === 'split')!;
const alike = {id: 9, type: 'buy' as const, date: '2026-01-05', shares: 14, price: 11};

test('the card says if what was recorded looks like the shares of a split', async () => {
  const {ask, user, log} = await openCopilot([step(BUY), answer('Recorded.')], {
    'POST /api/transactions': RECORDED,
    'GET /api/transactions': [{...split, looks_recorded_by: alike}],
  });
  await ask('Buy');
  await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
  await within(log).findByText('Recorded.');
  const remark = await within(await card()).findByText(/look like the 14 shares that the split of SPLT.MC/);
  expect(remark).toHaveTextContent('say so in Transactions');
});

test.each<[string, Use, unknown]>([
  ['another purchase looks like them', BUY, [{...split, looks_recorded_by: {...alike, id: 8}}]],
  ['it is a sale', {...BUY, type: 'sell'}, [{...split, looks_recorded_by: alike}]],
  ['it is not known', BUY, new Failure(500, {code: 'internal', message: 'Oops.'})],
])('the card says nothing of splits if %s, and the change is made', async (_, use, listed) => {
  const {ask, asked, user, log} = await openCopilot([step(use), answer('Recorded.')], {
    'POST /api/transactions': RECORDED,
    'GET /api/transactions': listed,
  });
  await ask('Buy');
  await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
  await within(log).findByText('Recorded.');
  expect(await card()).toHaveTextContent('✓ Done');
  expect(await card()).not.toHaveTextContent(/look like/);
  expect(results(asked()[1]!)[0]).toContain('Done.');
});

test('cancelling changes nothing, and the model knows', async () => {
  const {ask, asked, used, user, log} = await openCopilot([step(BUY), answer('All right.')]);
  await ask('Buy');
  await user.click(within(await card()).getByRole('button', {name: 'Cancel'}));
  await within(log).findByText('All right.');
  expect(changesIn(used())).toEqual([]);
  expect(results(asked()[1]!)).toEqual(['The customer declined: nothing was changed.']);
});

test('Stop also cancels the change that is waiting', async () => {
  const {ask, asked, used, user} = await openCopilot([step(BUY)]);
  await ask('Buy');
  const shown = await card();
  await user.click(screen.getByRole('button', {name: 'Stop'}));
  expect(shown).toHaveTextContent('Cancelled');
  expect(within(shown).queryByRole('button')).toBeNull();
  expect([asked().length, changesIn(used())]).toEqual([1, []]);
});

test('two changes are asked for one by one', async () => {
  const follow: Use = {tool: 'follow_ticker', symbol: 'NEW.MC'};
  const {ask, used, user, log} = await openCopilot([step(follow, SCRIP), answer('Both done.')], {
    'POST /api/watchlist': {symbol: 'NEW.MC'},
    'PUT /api/dividends/DIVI.MC/2026-07-27': undefined,
  });
  await ask('Both');
  const first = await card('Follow this ticker?');
  expect(first).toHaveTextContent('downloaded from Yahoo Finance');
  expect(screen.queryByRole('group', {name: /dividend/})).toBeNull();
  await user.click(within(first).getByRole('button', {name: 'Confirm'}));
  const second = await card(/dividend/);
  expect(second).toHaveTextContent(/DIVI.MC.*2026-07-27.*50.00 EUR.*Scrip \(shares\)/);
  await user.click(within(second).getByRole('button', {name: 'Confirm'}));
  await within(log).findByText('Both done.');
  expect(changesIn(used())).toEqual(['POST /api/watchlist', 'PUT /api/dividends/DIVI.MC/2026-07-27']);
});

test('it says if the ticker of a transaction will be followed too', async () => {
  const {ask} = await openCopilot([step({...BUY, symbol: 'NEW.MC', price: 0.00001234})]);
  await ask('Buy');
  const shown = await card();
  expect(shown).toHaveTextContent("You don't follow NEW.MC: it will be followed too.");
  expect(shown).toHaveTextContent('0.00001234, in the ticker');
});

test('the model is told why a change was rejected', async () => {
  const oversold = new Failure(409, {code: 'oversold', message: 'You only have 100 shares.'});
  const {ask, asked, user, log} = await openCopilot([step({...BUY, type: 'sell'}), answer('Too many.')], {
    'POST /api/transactions': oversold,
  });
  await ask('Sell');
  await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
  await within(log).findByText('Too many.');
  expect(await card()).toHaveTextContent('You only have 100 shares.');
  expect(results(asked()[1]!)).toEqual(['It failed: You only have 100 shares.']);
});

test.each([
  ['the app fails', () => Promise.resolve(Response.json(null, {status: 500}))],
  ['there is no answer', () => Promise.reject(new TypeError('Failed to fetch'))],
  [
    'the database is out',
    () => Promise.resolve(Response.json({code: 'storage_unavailable', message: 'No database.'}, {status: 503})),
  ],
])('a change without a clear answer stops the conversation: %s', async (_, reply) => {
  const {ask, asked, user, log} = await openCopilot([step(BUY)]);
  const api = globalThis.fetch;
  vi.stubGlobal('fetch', (address: string, options: RequestInit) =>
    address === '/api/transactions' && options.method?.toUpperCase() === 'POST' ? reply() : api(address, options),
  );
  await ask('Buy');
  await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
  expect(await within(log).findByText(/may or may not have been made. Check the page/)).toBeVisible();
  const panel = within(screen.getByRole('region', {name: 'Copilot'}));
  expect(panel.queryByRole('button', {name: /Try again|Stop/})).toBeNull();
  expect(asked()).toHaveLength(1);
});

test('trying again after an outage keeps the conversation, with the change that may have been made', async () => {
  const {ask, user, log} = await openCopilot([step(BUY)]);
  const api = globalThis.fetch;
  vi.stubGlobal('fetch', (address: string, options: RequestInit) =>
    address === '/api/transactions' && options.method === 'POST'
      ? Promise.reject(new TypeError('Failed to fetch'))
      : api(address, options),
  );
  await ask('Buy');
  await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
  await user.click(await screen.findByRole('button', {name: 'Try again'}));
  expect(await screen.findByRole('heading', {name: 'My profile'})).toBeVisible();
  expect(within(log).getByText(/may or may not have been made/)).toBeVisible();
  expect(await card()).toHaveTextContent('FLAT.MC');
});

test('a change can not be stopped while it is being sent', async () => {
  const {ask, user} = await openCopilot([step(BUY)]);
  const api = globalThis.fetch;
  vi.stubGlobal('fetch', (address: string, options: RequestInit) =>
    address === '/api/transactions' ? new Promise(() => {}) : api(address, options),
  );
  await ask('Buy');
  await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
  expect(screen.getByRole('button', {name: 'Stop'})).toBeDisabled();
  expect(await card()).toHaveTextContent('Sending…');
});

test('Try again after a change does not make it twice', async () => {
  const busy = new Failure(502, {code: 'copilot_unavailable', message: 'Busy.'});
  const {ask, used, user, log} = await openCopilot([step(BUY), busy, answer('Recorded.')], {
    'POST /api/transactions': RECORDED,
  });
  await ask('Buy');
  await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
  await user.click(await screen.findByRole('button', {name: 'Try again'}));
  await within(log).findByText('Recorded.');
  expect(changesIn(used())).toEqual(['POST /api/transactions']);
});

test.each<[string, unknown, unknown[], string]>([
  ['made', RECORDED, [new Failure(422, {code: 'copilot_rejected', message: 'It stopped.'})], 'it is made'],
  ['that may be made', new Failure(500, {code: 'internal', message: 'Oops.'}), [], 'may or may not be made'],
])(
  'the next questions say that there is a change %s, though its question had no answer',
  async (_, result, end, told) => {
    const {ask, asked, user, log} = await openCopilot([step(BUY), ...end, answer('Yes.'), answer('Bye.')], {
      'POST /api/transactions': result,
    });
    await ask('Buy');
    await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
    await within(log).findByText(/It stopped|The conversation has stopped/);
    expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
    await ask('Was it recorded?');
    await within(log).findByText('Yes.');
    await ask('Thanks');
    await within(log).findByText('Bye.');
    const [question, outcome, ...rest] = asked().at(-1)!.messages;
    expect(question!.text).toBe('Buy');
    expect(outcome!.text).toContain(told);
    expect(outcome!.text).toContain('"shares":123456789.5');
    expect(rest.map(({text}) => text)).toEqual(['Was it recorded?', 'Yes.', 'Thanks']);
  },
);

test('the next question says that a change was made, though its question was stopped', async () => {
  const {ask, asked, user, log} = await openCopilot([step(BUY), () => new Promise(() => {}), answer('Yes.')], {
    'POST /api/transactions': RECORDED,
  });
  await ask('Buy');
  await user.click(within(await card()).getByRole('button', {name: 'Confirm'}));
  await waitFor(() => expect(asked()).toHaveLength(2));
  await user.click(screen.getByRole('button', {name: 'Stop'}));
  await ask('Was it recorded?');
  await within(log).findByText('Yes.');
  expect(asked()[2]!.messages.map(({text}) => text)).toEqual([
    'Buy',
    expect.stringContaining('it is made'),
    'Was it recorded?',
  ]);
});

test.each<[string, Use, string]>([
  ['a dividend that does not exist', {...SCRIP, ex_date: '2026-07-28'}, 'No dividend of DIVI.MC was received'],
  [
    'a dividend recorded as a transaction',
    {...SCRIP, symbol: 'FLAT.MC', ex_date: '2026-09-15'},
    'have to be deleted first',
  ],
  ['a ticker already followed', {tool: 'follow_ticker', symbol: 'ACME.MC'}, 'already follows'],
])('there is nothing to confirm for %s', async (_, use, reason) => {
  const {ask, asked, used, log} = await openCopilot([step(use), answer('It cannot be.')]);
  await ask('Do it');
  await within(log).findByText('It cannot be.');
  expect(results(asked()[1]!)).toEqual([expect.stringContaining(reason)]);
  expect(screen.queryByRole('group')).toBeNull();
  expect(changesIn(used())).toEqual([]);
});

test('a dividend recorded as a transaction while its card waited is not changed', async () => {
  const {ask, asked, used, user, log} = await openCopilot([step(SCRIP), answer('It cannot be.')]);
  await ask('I took it in shares');
  const shown = await card(/dividend/);
  const api = globalThis.fetch;
  vi.stubGlobal('fetch', async (address: string, options: RequestInit) => {
    const response = await api(address, options);
    if (address !== '/api/dividends') return response;
    const dividends = (await response.json()) as Schemas['Dividends'];
    const payments = dividends.payments.map(payment => ({...payment, recorded: true}));
    return new Response(JSON.stringify({...dividends, payments}));
  });
  await user.click(within(shown).getByRole('button', {name: 'Confirm'}));
  await within(log).findByText('It cannot be.');
  expect(within(shown).getByRole('alert')).toHaveTextContent('recorded as a Scrip dividend transaction');
  expect(results(asked()[1]!)[0]).toContain('It failed');
  expect(changesIn(used())).toEqual([]);
});

test.each([
  ['storage_unavailable', 503, 1],
  ['internal', 500, 2],
])('nothing is sent, nor said to be unclear, if checking the dividend again fails: %s', async (code, status, steps) => {
  const {ask, asked, used, user, log} = await openCopilot([step(SCRIP), answer('It cannot be.')]);
  await ask('I took it in shares');
  const shown = await card(/dividend/);
  const api = globalThis.fetch;
  vi.stubGlobal('fetch', (address: string, options: RequestInit) =>
    address === '/api/dividends'
      ? Promise.resolve(Response.json({code, message: 'It broke.'}, {status}))
      : api(address, options),
  );
  await user.click(within(shown).getByRole('button', {name: 'Confirm'}));
  expect(await within(shown).findByRole('alert')).toHaveTextContent('It broke.');
  await waitFor(() => expect(screen.queryByRole('button', {name: 'Stop'})).toBeNull());
  expect(asked()).toHaveLength(steps);
  expect(log).not.toHaveTextContent('may or may not');
  expect(screen.queryByRole('button', {name: 'Send'})).toBeVisible();
  expect(changesIn(used())).toEqual([]);
});

test('a change being prepared when it was stopped is not asked for later', async () => {
  const {ask, user, log} = await openCopilot([step(BUY), answer('Second.')]);
  const api = globalThis.fetch;
  let arrive = () => {};
  vi.stubGlobal('fetch', async (address: string, options: RequestInit) => {
    if (address === '/api/watchlist') await new Promise<void>(resolve => (arrive = resolve));
    return api(address, options);
  });
  await ask('Buy');
  await user.click(screen.getByRole('button', {name: 'Stop'}));
  await ask('Something else');
  arrive();
  await within(log).findByText('Second.');
  await waitFor(() => expect(queryClient.isFetching()).toBe(0));
  expect(screen.queryByRole('group')).toBeNull();
});

test('a change made on the page meanwhile does not end what is being looked up', async () => {
  const {ask, asked, log} = await openCopilot([step({tool: 'get_portfolio', period: '1mo'}), answer('Fine.')]);
  const api = globalThis.fetch;
  const waiting: (() => void)[] = [];
  vi.stubGlobal('fetch', async (address: string, options: RequestInit) => {
    if (address.startsWith('/api/portfolio') && !waiting.length) {
      await new Promise<void>(resolve => waiting.push(resolve));
    }
    return api(address, options);
  });
  await ask('How is it going?');
  await waitFor(() => expect(waiting).toHaveLength(1));
  await discardKeptData(); // what any change on a page does
  waiting[0]!();
  expect(await within(log).findByText('Fine.')).toBeVisible();
  expect(results(asked()[1]!)[0]).toContain('"period_gain":150');
});

test('a model that writes too much ends the question, without a Try again that would fail', async () => {
  const wordy = () => ({...step({tool: 'list_followed_tickers'}), text: 'a'.repeat(160_000)});
  const {ask, asked, log} = await openCopilot([wordy(), wordy()]);
  await ask('Everything');
  expect(await within(log).findByText(/needs too much data/)).toBeVisible();
  expect(asked()).toHaveLength(2);
  expect(screen.queryByRole('button', {name: 'Try again'})).toBeNull();
});

test('a change that is not asked for is shown as failed', async () => {
  const followed = step({tool: 'follow_ticker', symbol: watchlist[0]!.symbol});
  const {ask, log} = await openCopilot([followed, answer('You already do.')]);
  await ask('Follow it');
  await within(log).findByText('You already do.');
  expect(log).toHaveTextContent(`Follow ${watchlist[0]!.symbol} (failed)`);
});
