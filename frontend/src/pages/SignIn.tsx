import {useState} from 'react';
import {useSearchParams} from 'react-router';
import {LanguageMenu} from '../components/LanguageMenu';
import {Message} from '../components/Message';
import {currentLanguage, type Language, setLanguage, visitorsChoice} from '../language';
import {t} from '../texts';

export function SignIn({configured}: {configured: boolean}) {
  const [parameters] = useSearchParams();
  const [chosen, setChosen] = useState(visitorsChoice.read);
  const result = parameters.get('sign_in') ?? '';
  const rejected = Object.entries(t().signIn.rejected).find(([name]) => name === result)?.[1];
  return (
    <div className="app alone">
      <div className="content">
        <header className="top-bar">
          <LanguageMenu
            value={currentLanguage()}
            onChange={language => {
              visitorsChoice.keep(language);
              setLanguage(language);
              setChosen(language);
            }}
          />
        </header>
        <main className="stack">
          <h1>StockAnalyst</h1>
          <p>{t().signIn.introduction}</p>
          {configured && rejected && <Message kind="warning">{rejected}</Message>}
          {!configured && <Message kind="warning">{t().signIn.notConfigured}</Message>}
          {configured && (
            <div>
              <SignInButton chooseAccount={result === 'no_email'} language={chosen} />
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

/** Without a language chosen here, that of the account stays as it is. */
function SignInButton({chooseAccount, language}: {chooseAccount: boolean; language: Language | null}) {
  const parameters = new URLSearchParams({
    ...(chooseAccount && {choose_account: 'true'}),
    ...(language && {language}),
  }).toString();
  return (
    <button
      type="button"
      className="button primary"
      onClick={() => window.location.assign(parameters ? `/login?${parameters}` : '/login')}
    >
      {chooseAccount ? t().signIn.withAnother : t().signIn.withGoogle}
    </button>
  );
}
