/** The error that replaces the whole page, such as a database that can't be reached. */
import {useSyncExternalStore} from 'react';
import type {ApiError} from './client';

let outage: ApiError | null = null;
const listeners = new Set<() => void>();

export function setOutage(error: ApiError | null) {
  outage = error;
  listeners.forEach(notify => notify());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

export function currentOutage() {
  return outage;
}

export function useOutage() {
  return useSyncExternalStore(subscribe, () => outage);
}
