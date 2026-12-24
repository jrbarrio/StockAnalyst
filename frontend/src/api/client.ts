/** Requests to the API. Their addresses, parameters and results are checked against its description. */
import type {components, paths} from './schema';

export type Schemas = components['schemas'];
type ErrorCode = Schemas['Error']['code'] | 'unreachable';
type Method = 'get' | 'post' | 'put' | 'delete';

type PathsWith<M extends Method> = {[P in keyof paths]: paths[P][M] extends object ? P : never}[keyof paths];
type Options<O> = (O extends {parameters: infer P} ? Pick<P, keyof P & ('path' | 'query')> : unknown) &
  (O extends {requestBody: {content: {'application/json': infer B}}} ? {body: B} : unknown);
type Result<O> = O extends {responses: infer R}
  ? R extends {200: {content: {'application/json': infer T}}}
    ? T
    : R extends {201: {content: {'application/json': infer T}}}
      ? T
      : void
  : never;

export class ApiError extends Error {
  constructor(
    readonly code: ErrorCode,
    message: string,
  ) {
    super(message);
  }
}

/** Whether the error leaves nothing to show on the page, whatever part of it asked. */
export function stopsThePage({code}: ApiError) {
  return ['storage_unavailable', 'unreachable', 'customer_changed'].includes(code);
}

let shownCustomer: number | undefined;

/** Every request says whose page this is: another tab may have changed who is signed in. */
export function setShownCustomer(id: number) {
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

export async function logOut() {
  await contentOf(await send('post', '/logout'));
}

async function contentOf(response: Response) {
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    throw new ApiError(problem?.code ?? 'internal', problem?.message ?? 'Something went wrong.');
  }
  if (response.status === 204) return undefined;
  return response.json().catch(() => {
    throw unreachable(); // the connection was lost halfway
  });
}

async function send(method: Method, address: string, body?: unknown, signal?: AbortSignal) {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (shownCustomer !== undefined) headers['X-Customer'] = String(shownCustomer);
  try {
    return await fetch(address, {
      method: method.toUpperCase(),
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch {
    throw unreachable();
  }
}

function unreachable() {
  return new ApiError('unreachable', 'The app does not answer. Check that it is running, and try again.');
}

function search(query: Record<string, unknown>) {
  const parameters = new URLSearchParams();
  for (const [name, value] of Object.entries(query)) {
    for (const item of Array.isArray(value) ? value : [value]) parameters.append(name, String(item));
  }
  return parameters.size ? `?${parameters}` : '';
}
