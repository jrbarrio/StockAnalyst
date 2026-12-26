/** The Copilot over a stand-in for its model. */
import {screen} from '@testing-library/react';
import {vi} from 'vitest';
import {type Schemas} from '../api/client';
import {Failure, openApp} from './app';

export type Use = NonNullable<Schemas['CheckedCall']['use']>;
export type Body = Schemas['Conversation'];

let calls = 0;

export function call(use: Use): Schemas['CheckedCall'] {
  return {id: `c${++calls}`, name: use.tool, arguments: JSON.stringify(use), use, problem: null};
}

export const step = (...uses: Use[]) => ({text: '', calls: uses.map(call)});
export const answer = (text: string) => ({text, calls: []});

/** The app with the Copilot open, which gets these steps in turn. A function can wait before giving its own. */
export async function openCopilot(steps: unknown[], changes: Record<string, unknown> = {}, address = '/profile') {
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

export const results = (body: Body) => body.messages.filter(({role}) => role === 'tool').map(({text}) => text);
