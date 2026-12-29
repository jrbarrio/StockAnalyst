import type {Schemas} from '../../api/client';
import {Menu, MenuOption} from '../../components/Menu';
import {placeBy} from '../../components/placing';
import {t} from '../../texts';

type Type = Schemas['NewTransaction']['type'];

interface Props {
  transaction: string; // what tells it apart, for screen readers
  recorded: Type;
  disabled: boolean;
  onChange: (type: Type) => void;
}

/** The types into which a transaction can be changed. */
export function ChangeType({transaction, recorded, disabled, onChange}: Props) {
  const {history: texts, transactionTypes: types} = t();
  return (
    <Menu label={texts.changeType} title={texts.typeOf(transaction)} placing={placeBy} disabled={disabled}>
      <p className="caption">{texts.changeTo(types[recorded])}</p>
      {(Object.keys(types) as Type[])
        .filter(type => type !== recorded)
        .map(type => (
          <MenuOption key={type} onChoose={() => onChange(type)}>
            {types[type]}
          </MenuOption>
        ))}
    </Menu>
  );
}
