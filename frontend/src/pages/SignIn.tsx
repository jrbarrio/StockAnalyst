import {useSearchParams} from 'react-router';
import {Message} from '../components/Message';

const REJECTED: Record<string, string> = {
  no_email: "Your Google account didn't share an email address, which StockAnalyst needs. Try another account.",
  no_database:
    'Could not connect to the database. Start it with `make db-up` and sign in again. The reason is in the ' +
    'log of the app.',
  failed: "The sign-in with Google didn't finish. Try again.",
};

export function SignIn({configured}: {configured: boolean}) {
  const [parameters] = useSearchParams();
  const result = parameters.get('sign_in') ?? '';
  const rejected = REJECTED[result];
  return (
    <div className="app alone">
      <main className="stack">
        <h1>StockAnalyst</h1>
        <p>Sign in to keep your own list of stocks and browse their prices, financials, dividends and news.</p>
        {configured && rejected && <Message kind="warning">{rejected}</Message>}
        {!configured && (
          <Message kind="warning">
            {'Google sign-in is not configured yet. Fill in the client id and secret, and the cookie secret, in ' +
              '`secrets.toml` (see `secrets.toml.example`) and restart the app.'}
          </Message>
        )}
        {configured && (
          <div>
            <SignInButton chooseAccount={result === 'no_email'} />
          </div>
        )}
      </main>
    </div>
  );
}

function SignInButton({chooseAccount}: {chooseAccount: boolean}) {
  return (
    <button
      type="button"
      className="button primary"
      onClick={() => window.location.assign(chooseAccount ? '/login?choose_account=true' : '/login')}
    >
      {chooseAccount ? 'Sign in with another account' : 'Sign in with Google'}
    </button>
  );
}
