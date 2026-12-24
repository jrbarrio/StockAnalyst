import type {Schemas} from '../api/client';
import {localDate, localTime, NOTHING} from '../format';

export function Profile({customer}: {customer: Schemas['Account']}) {
  const {name, email, created_at: since, last_login_at: login} = customer;
  const account = {
    Name: name || NOTHING,
    Email: email,
    'Member since': since ? localDate(since) : NOTHING,
    'Signed in': login ? `${localDate(login)} ${localTime(login)}` : NOTHING,
  };
  return (
    <div className="stack">
      <h1>My profile</h1>
      <dl className="card account">
        {Object.entries(account).map(([label, value]) => (
          <div key={label}>
            <dt className="caption">{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <p className="caption">Signed in with your Google account. Your name and email come from Google.</p>
    </div>
  );
}
