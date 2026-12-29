/** The numbers that the customer types. A browser set to English drops the comma of 10,35 without saying so, and gives 1035:
 * so the app reads them itself, with the rule of the files that are imported (domain/written_values.py). */
import {decimalMark} from '../../format';
import {currentLanguage, type Language} from '../../language';

/** What a text says: a number, or the two that it can be, or nothing that can be read. */
export type Typed = {number: number | null} | {withDecimals: string; without: string} | 'unreadable';

const NUMBER = /^[+-]?[\d.,]*\d$/;

/** The mark of the page's language is the decimal one, and another that can only be read in one way is accepted. The rest is
 * never guessed, nor is what was typed with the page in another language, where it can have been the other number. */
export function readTyped(typed: string, typedIn: Language = currentLanguage()): Typed {
  const text = typed.trim();
  if (!text) return {number: null};
  const marks = [',', '.'].filter(mark => canBeDecimal(text, mark));
  if (!marks.length) return 'unreadable';
  const mark = marks.includes(decimalMark()) ? decimalMark() : marks[0]!;
  if (marks.length > 1 && /[.,]/.test(text) && (!text.includes(mark) || typedIn !== currentLanguage())) {
    const [whole, decimals] = text.split(/[.,]/);
    return {withDecimals: `${whole}${mark}${decimals}0`, without: `${whole}${decimals}`};
  }
  return {number: Number(text.replaceAll(mark === '.' ? ',' : '.', '').replace(mark, '.'))};
}

function canBeDecimal(text: string, mark: string) {
  if (!NUMBER.test(text)) return false;
  const [whole, ...decimals] = text.replace(/^[+-]/, '').split(mark) as [string, ...string[]];
  if (decimals.length > 1 || !/^\d*$/.test(decimals[0] ?? '')) return false;
  const [first, ...groups] = whole.split(mark === '.' ? ',' : '.') as [string, ...string[]];
  return !groups.length || (/^[1-9]\d{0,2}$/.test(first) && groups.every(group => /^\d{3}$/.test(group)));
}
