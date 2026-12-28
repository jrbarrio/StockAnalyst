import {type Schemas, textOf} from '../api/client';
import {useChooseLanguage} from '../api/queries';
import {LanguageChoice} from '../components/LanguageChoice';
import {Message} from '../components/Message';
import {localDate, localTime, NOTHING} from '../format';
import {t} from '../texts';

export function Profile({customer}: {customer: Schemas['Account']}) {
  const {name, email, created_at: since, last_login_at: login} = customer;
  const texts = t().profile;
  const choose = useChooseLanguage();
  const account = {
    [texts.name]: name || NOTHING,
    [texts.email]: email,
    [texts.memberSince]: since ? localDate(since) : NOTHING,
    [texts.signedIn]: login ? `${localDate(login)} ${localTime(login)}` : NOTHING,
  };
  return (
    <div className="stack">
      <h1>{t().pages.profile}</h1>
      <dl className="card account">
        {Object.entries(account).map(([label, value]) => (
          <div key={label}>
            <dt className="caption">{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <p className="caption">{texts.fromGoogle}</p>
      <LanguageChoice
        value={choose.isPending ? choose.variables : undefined}
        onChange={language => choose.mutate(language)}
      />
      {choose.isError && <Message kind="error">{textOf(choose.error)(t())}</Message>}
    </div>
  );
}
