import {type Language, LANGUAGE_NAMES, LANGUAGES} from '../language';
import {t} from '../texts';
import {Icon} from './Icon';
import {Menu, MenuOption} from './Menu';
import {placeBelow} from './placing';

interface Props {
  value: Language; // the one that is being saved, if it isn't yet that of the page
  onChange: (language: Language) => void;
}

export function LanguageMenu({value, onChange}: Props) {
  const label = (
    <>
      <span className="whole">
        <Icon name="language" />
        {LANGUAGE_NAMES[value]}
      </span>
      <span className="short">{value.toUpperCase()}</span>
      <Icon name="open" small />
    </>
  );
  return (
    <Menu label={label} name={`${t().language}: ${LANGUAGE_NAMES[value]}`} title={t().language} placing={placeBelow}>
      {LANGUAGES.map(language => (
        <MenuOption
          key={language}
          lang={language}
          current={language === value}
          onChoose={() => language !== value && onChange(language)}
        >
          {LANGUAGE_NAMES[language]}
          {language === value && <Icon name="check" />}
        </MenuOption>
      ))}
    </Menu>
  );
}
