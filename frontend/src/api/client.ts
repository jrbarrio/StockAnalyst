/** Requests to the API. Their addresses, parameters and results are checked against its description. */
import type {components, paths} from './schema';
import {currentLanguage} from '../language';
import {inEnglish, reasonText, type Text} from '../texts';

export type Schemas = components['schemas'];
type ErrorCode = Schemas['Error']['code'] | 'unreachable';
type Method = 'get' | 'post' | 'put' | 'delete';

type PathsWith<M extends Method> = {[P in keyof paths]: paths[P][M] extends object ? P : never}[keyof paths];
type Options<O> = (O extends {parameters: infer P} ? Pick<P, keyof P & ('path' | 'query')> : unknown) &
  (O extends {requestBody: {content: {'application/json': infer B}}}
    ? {body: B}
    : O extends {requestBody: {content: {'application/octet-stream': string}}}
      ? {body: Blob}
      : unknown);
type Result<O> = O extends {responses: infer R}
  ? R extends {200: {content: {'application/json': infer T}}}
    ? T
    : R extends {201: {content: {'application/json': infer T}}}
      ? T
      : void
  : never;

export class ApiError extends Error {
  /** `text` is what to tell the customer. */
  constructor(
    readonly code: ErrorCode,
    readonly text: Text,
  ) {
    super(inEnglish(text));
  }
}

/** What to tell the customer about any error. */
export function textOf(error: unknown): Text {
  return error instanceof ApiError ? error.text : texts => texts.errors.unexpected;
}

/** Whether the error leaves nothing to show on the page, whatever part of it asked. */
export function stopsThePage({code}: ApiError) {
  return ['storage_unavailable', 'unreachable', 'customer_changed'].includes(code);
}

let shownCustomer: number | undefined;

/** Every request says whose page this is: another tab may have changed who is signed in. The page can't become that of
 * another customer without loading it again, as it keeps answers, the conversation and the file to import. */
export function setShownCustomer(id: number) {
  if (shownCustomer !== undefined && shownCustomer !== id)
    throw new ApiError('customer_changed', texts => texts.errors.anotherAccount);
  shownCustomer = id;
}

export async function request<M extends Method, P extends PathsWith<M>>(
  method: M,
  path: P,
  options: Options<paths[P][M]>,
  signal?: AbortSignal,
): Promise<Result<paths[P][M]>> {
  const {
    path: names = {},
    query = {},
    body,
  } = options as {path?: Record<string, string>; query?: Record<string, unknown>; body?: unknown};
  const address = (path as string).replace(/{(\w+)}/g, (_, name) => encodeURIComponent(names[name]!));
  const response = await send(method, address + search(query), body, signal);
  return contentOf(response);
}

export type ExportFormat = paths['/api/export/{extension}']['get']['parameters']['path']['extension'];

/** The portfolio as a file. With a link instead, X-Customer couldn't be sent nor an error shown on the page. */
export async function requestPortfolioFile(format: ExportFormat, signal?: AbortSignal) {
  const response = await send('get', `/api/export/${format}?language=${currentLanguage()}`, undefined, signal);
  if (!response.ok) throw await problemOf(response);
  const content = await response.blob().catch(() => {
    throw unreachable(); // the connection was lost halfway
  });
  const name = /filename="(.+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1];
  return {content, name: name ?? `stockanalyst.${format}`};
}

export function save({content, name}: {content: Blob; name: string}) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(content);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000); // some browsers read it after the click
}

export async function logOut() {
  await contentOf(await send('post', '/logout'));
}

async function contentOf(response: Response) {
  if (!response.ok) throw await problemOf(response);
  if (response.status === 204) return undefined;
  return response.json().catch(() => {
    throw unreachable(); // the connection was lost halfway
  });
}

async function problemOf(response: Response) {
  const problem: Schemas['Error'] | null = await response.json().catch(() => null);
  if (!problem?.reason) return new ApiError('internal', texts => texts.errors.unexpected);
  return new ApiError(problem.code, reasonText(problem.reason, problem.values));
}

async function send(method: Method, address: string, body?: unknown, signal?: AbortSignal) {
  const headers: Record<string, string> = {};
  if (body !== undefined)
    headers['Content-Type'] = body instanceof Blob ? 'application/octet-stream' : 'application/json';
  if (shownCustomer !== undefined) headers['X-Customer'] = String(shownCustomer);
  try {
    return await fetch(address, {
      method: method.toUpperCase(),
      headers,
      body: body === undefined || body instanceof Blob ? body : JSON.stringify(body),
      signal,
    });
  } catch {
    throw unreachable();
  }
}

function unreachable() {
  return new ApiError('unreachable', texts => texts.errors.unreachable);
}

function search(query: Record<string, unknown>) {
  const parameters = new URLSearchParams();
  for (const [name, value] of Object.entries(query)) {
    for (const item of Array.isArray(value) ? value : [value]) parameters.append(name, String(item));
  }
  return parameters.size ? `?${parameters}` : '';
}
