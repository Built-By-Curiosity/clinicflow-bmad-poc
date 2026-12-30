import type { LoginResponse } from '@clinicflow/api-types';
import { useCallback, useEffect, useState } from 'react';
import { getHealth } from './api/client';
import { LoginPage } from './pages/LoginPage';
import { StaffArea } from './StaffArea';

type ApiState = 'checking' | 'ok' | 'unreachable';

export function App() {
  const [api, setApi] = useState<ApiState>('checking');
  // The login is kept in memory only (AD-6), so reloading the page logs out.
  const [login, setLogin] = useState<LoginResponse | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    getHealth()
      .then((h) => setApi(h.status === 'ok' ? 'ok' : 'unreachable'))
      .catch(() => setApi('unreachable'));
  }, []);

  const endSession = useCallback(() => {
    setNotice('Your session expired. Log in again.');
    setLogin(null);
  }, []);

  function logOut() {
    setNotice(null);
    setLogin(null);
    window.location.hash = '#/'; // the next login opens on that role's own day
  }

  return (
    <>
      {login ? (
        <StaffArea login={login} onSessionEnded={endSession} onLogOut={logOut} />
      ) : (
        <>
          <header className="topbar">
            <h1>ClinicFlow</h1>
          </header>
          <main className="page page-narrow">
            <LoginPage notice={notice} onLoggedIn={setLogin} />
          </main>
        </>
      )}
      <footer className="api-status">
        API status: <strong data-testid="api-status">{api}</strong>
      </footer>
    </>
  );
}
