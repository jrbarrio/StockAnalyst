/** The error that replaces the whole page, such as a database that can't be reached. */
import {useSyncExternalStore} from 'react';
import type {ApiError} from './client';

let outage: ApiError | null = null;
const listeners = new Set<() => void>();

/** That another account has signed in is never replaced by another error: only loading the page again solves it. */
export function setOutage(error: ApiError | null) {
  if (error && outage?.code === 'customer_changed') return;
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
