import type { LoginResponse } from '@clinicflow/api-types';
import { useState } from 'react';
import type { FormEvent } from 'react';
import { logIn } from '../api/client';

interface Props {
  notice: string | null;
  onLoggedIn: (login: LoginResponse) => void;
}

export function LoginPage({ notice, onLoggedIn }: Props) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(notice);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const login = await logIn({ email, password });
      if (login) {
        onLoggedIn(login);
        return;
      }
      setMessage('Wrong email or password.');
    } catch {
      setMessage('Could not log in. Try again later.');
    }
    setBusy(false);
  }

  return (
    <form className="panel" onSubmit={submit}>
      <h2>Log in</h2>
      {message && <p role="alert">{message}</p>}
      <div className="fields">
        {' '}
        <p>
          <label>
            Email{' '}
            <input
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
        </p>
        <p>
          <label>
            Password{' '}
            <input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
        </p>
      </div>{' '}
      <button className="primary" disabled={busy}>
        Log in
      </button>
    </form>
  );
}
