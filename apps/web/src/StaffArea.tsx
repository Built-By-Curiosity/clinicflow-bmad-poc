import type { LoginResponse } from '@clinicflow/api-types';
import { Fragment, useMemo, useState, useSyncExternalStore } from 'react';
import { createStaffApi } from './api/client';
import { PAGES } from './pages';

function subscribeToHash(onChange: () => void) {
  window.addEventListener('hashchange', onChange);
  return () => window.removeEventListener('hashchange', onChange);
}

interface Props {
  login: LoginResponse;
  onSessionEnded: () => void;
  onLogOut: () => void;
}

/** Everything behind the login: the role's menu and the page named by the URL hash. */
export function StaffArea({ login, onSessionEnded, onLogOut }: Props) {
  const hash = useSyncExternalStore(subscribeToHash, () => window.location.hash);
  const [visit, setVisit] = useState(0);
  const api = useMemo(
    () => createStaffApi(login.access_token, onSessionEnded),
    [login.access_token, onSessionEnded],
  );
  const { name, role } = login.staff;
  const menu = PAGES.filter((p) => p.roles.includes(role));
  const page = PAGES.find((p) => p.hash === hash) ?? menu[0];
  if (!page) throw new Error(`No pages for ${role}`);

  return (
    <>
      <header className="topbar">
        <h1>ClinicFlow</h1>
        <nav aria-label="Main">
          <ul>
            {menu.map((p) => (
              <li key={p.hash}>
                <a
                  href={p.hash}
                  aria-current={p === page ? 'page' : undefined}
                  // The current page's own link opens it afresh, such as from a booking to the day.
                  onClick={() => p === page && setVisit((v) => v + 1)}
                >
                  {p.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <p className="user">
          {name} ({role}) <button onClick={onLogOut}>Log out</button>
        </p>
      </header>
      <main className="page">
        {page.roles.includes(role) ? (
          <Fragment key={visit}>{page.render(api, login.staff)}</Fragment>
        ) : (
          <p role="alert">Your role does not allow this page.</p>
        )}
      </main>
    </>
  );
}
