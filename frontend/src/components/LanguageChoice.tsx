import {currentLanguage, type Language, LANGUAGE_NAMES, LANGUAGES} from '../language';
import {t} from '../texts';
import {Choice} from './Choice';

interface Properties {
  value?: Language; // the one that is being saved, if it isn't yet that of the page
  onChange: (language: Language) => void;
}

export function LanguageChoice({value = currentLanguage(), onChange}: Properties) {
  return <Choice label={t().language} options={LANGUAGES} names={LANGUAGE_NAMES} value={value} onChange={onChange} />;
}
