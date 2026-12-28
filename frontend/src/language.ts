/** The language of the page. It is outside React because figures and charts are also written outside components: the root of
 * the page listens to it, and draws everything again when it changes. */
import {useSyncExternalStore} from 'react';

export const LANGUAGES = ['en', 'es'] as const;
export type Language = (typeof LANGUAGES)[number];
/** Each in its own language, so that whoever reads only that one finds it. */
export const LANGUAGE_NAMES: Record<Language, string> = {en: 'English', es: 'Español'};

let language: Language = 'en';
const listeners = new Set<() => void>();

export function currentLanguage() {
  return language;
}

export function setLanguage(chosen: Language) {
  language = chosen;
  document.documentElement.lang = chosen;
  listeners.forEach(notify => notify());
}

/** The first language of the browser that is one of the app's, in any of its variants, such as es-MX. */
export function browserLanguage(): Language {
  const wanted = navigator.languages.map(tag => tag.toLowerCase().split('-')[0]);
  return wanted.map(known).find(found => found !== null) ?? 'en';
}

const known = (tag: string | null | undefined) => LANGUAGES.find(language => language === tag) ?? null;

/** What a visitor has chosen on the sign-in page, which belongs to no account yet. It stays in the tab until they have
 * signed in, for when Google sends them back without having finished. */
export const visitorsChoice = {
  read() {
    try {
      return known(sessionStorage.getItem(CHOSEN));
    } catch {
      return null; // the browser doesn't let the page remember anything
    }
  },
  keep(chosen: Language) {
    try {
      sessionStorage.setItem(CHOSEN, chosen);
    } catch {
      // it still goes with the button
    }
  },
  forget() {
    try {
      sessionStorage.removeItem(CHOSEN);
    } catch {
      // there is nothing to forget
    }
  },
};
const CHOSEN = 'language';

/** Writes something in another language, without changing that of the page. */
export function inLanguage<T>(other: Language, write: () => T): T {
  const shown = language;
  language = other;
  try {
    return write();
  } finally {
    language = shown;
  }
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

export function useLanguage() {
  return useSyncExternalStore(subscribe, currentLanguage);
}
