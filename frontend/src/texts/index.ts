/** Every text that the app writes, in each language. */
import {currentLanguage, inLanguage, type Language} from '../language';
import type {Schemas} from '../api/client';
import {en} from './en';
import {es} from './es';
import type {Reason, Values} from './reasons';

type Widened<T> = T extends string
  ? string
  : T extends (...values: infer V) => string
    ? (...values: V) => string
    : {[K in keyof T]: Widened<T[K]>};

/** What a language has to have. Without one of the texts, or with one that takes other values, it doesn't compile. */
export type Texts = Widened<typeof en>;

/** A text to write when it is shown, for what stays on the page when the language changes. */
export type Text = (texts: Texts) => string;

const CATALOGUES: Record<Language, Texts> = {en, es};

/** The sentence of a reason, which a page older than the server may not have. A value of a file goes after its column. */
export function reasonText(reason: Reason, values: Schemas['Values']): Text {
  return texts => {
    const sentence = texts.reasons[reason]?.(values as Values) ?? texts.errors.drawing;
    return values.column ? `${values.column}: ${sentence}` : sentence;
  };
}

/** The texts in the language of the page. */
export function t(): Texts {
  return CATALOGUES[currentLanguage()];
}

/** For the language model, which is always told things in English. */
export function inEnglish(text: Text) {
  return inLanguage('en', () => text(en)); // and its figures
}
