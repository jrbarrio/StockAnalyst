import {screen, within} from '@testing-library/react';
import {expect, test} from 'vitest';
import {openApp} from '../testing/app';

test('the best ticker is selected, and pressing another one selects it', async () => {
  const {user} = openApp('/alerts');
  expect(await screen.findByRole('heading', {name: 'VALUE.MC, Value Iberia'})).toBeVisible();
  const pending = screen.getByRole('button', {name: 'PEND.MC: PEND.MC, 0 timing signals and 1 fundamentals met'});
  await user.click(pending);
  expect(screen.getByRole('heading', {name: 'PEND.MC'})).toBeVisible();
  expect(pending).toHaveAttribute('aria-pressed', 'true');
});

test('each ticker is in the cell of the criteria it meets', async () => {
  openApp('/alerts');
  const value = await screen.findByRole('button', {name: /^VALUE.MC: .*, entry signal$/});
  expect(value.closest('[data-timing]')).toHaveAttribute('data-timing', '1');
  expect(value.closest('[data-timing]')).toHaveAttribute('data-fundamentals', '1');
});

test('the criteria of the selected ticker say whether they are met, or not known', async () => {
  openApp('/alerts?symbol=PEND.MC');
  expect((await screen.findByText(/P\/E under 20/)).textContent).toBe('✓ P/E under 20 · Trailing P/E 12.0');
  expect(screen.getByText(/RSI recovering/).textContent).toBe(
    '✗ RSI recovering from oversold · RSI 55.0, lowest 41.0 in the last 10 trading days',
  );
  expect(screen.getByText(/Bollinger/).textContent).toBe(
    '– Price near or below the lower Bollinger band · Not enough price history',
  );
});

test('the ranking opens a ticker', async () => {
  const {user} = openApp('/alerts');
  await screen.findByRole('heading', {name: 'Ranking'});
  await user.click(screen.getAllByRole('button', {name: 'Open'})[0]!);
  expect(await screen.findByText(/My tickers \(1\)/)).toBeVisible();
});

test('the totals are in the sidebar', async () => {
  openApp('/alerts');
  const sidebar = await screen.findByRole('complementary');
  expect(await within(sidebar).findByText('Tickers checked')).toBeVisible();
});

test('without tickers there is nothing to check', async () => {
  openApp('/alerts', {'GET /api/alerts': {alerts: [], totals: {all_met: 0, entry_signals: 0, checked: 0}}});
  expect(await screen.findByText(/No tickers to check yet/)).toBeVisible();
});
