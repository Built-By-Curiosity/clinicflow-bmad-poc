import type { LoginResponse } from '@clinicflow/api-types';
import { useMemo, useSyncExternalStore } from 'react';
import { createStaffApi } from './api/client';
import { HOME, PAGES } from './pages';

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
  const api = useMemo(
    () => createStaffApi(login.access_token, onSessionEnded),
    [login.access_token, onSessionEnded],
  );
  const { name, role } = login.staff;
  const page = PAGES.find((p) => p.hash === hash) ?? HOME;

  return (
    <>
      <p>
        {name} ({role}) <button onClick={onLogOut}>Log out</button>
      </p>
      <nav aria-label="Main">
        <ul>
          {PAGES.filter((p) => p.roles.includes(role)).map((p) => (
            <li key={p.hash}>
              <a href={p.hash} aria-current={p === page ? 'page' : undefined}>
                {p.label}
              </a>
            </li>
          ))}
        </ul>
      </nav>
      {page.roles.includes(role) ? (
        page.render(api, login.staff)
      ) : (
        <p role="alert">Your role does not allow this page.</p>
      )}
    </>
  );
}
