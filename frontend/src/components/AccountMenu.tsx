import {useLocation, useNavigate} from 'react-router';
import {t} from '../texts';
import {Icon} from './Icon';
import {Menu, MenuOption} from './Menu';
import {placeBelow} from './placing';

interface Props {
  name: string;
  leaving: boolean;
  onLogOut: () => void;
}

export function AccountMenu({name, leaving, onLogOut}: Props) {
  const navigate = useNavigate();
  const onProfile = useLocation().pathname === '/profile';
  const {layout: texts, pages} = t();
  return (
    <Menu
      label={<Icon name="profile" />}
      name={texts.accountOf(name)}
      title={texts.account}
      heading={texts.signedInAs(name)}
      placing={placeBelow}
      disabled={leaving}
    >
      <MenuOption current={onProfile} onChoose={() => !onProfile && void navigate('/profile')}>
        {pages.profile}
      </MenuOption>
      <hr />
      <MenuOption onChoose={onLogOut}>{texts.logOut}</MenuOption>
    </Menu>
  );
}
