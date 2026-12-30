import type { CreateStaffRequest, Role, StaffListItem } from '@clinicflow/api-types';
import { useState } from 'react';
import type { FormEvent } from 'react';
import { ApiError } from '../api/client';
import type { StaffApi } from '../api/client';

const ROLES: readonly Role[] = ['RECEPTIONIST', 'DOCTOR', 'ADMIN'];
const EMPTY: CreateStaffRequest = { name: '', email: '', role: 'RECEPTIONIST', password: '' };

function explain(error: unknown): string {
  const status = error instanceof ApiError ? error.status : null;
  if (status === 409) return 'That email is already used by another account.';
  if (status === 422)
    return 'Check the name, the email and the password: at least 8 characters, and at most 72 (fewer with accented letters).';
  return 'Could not create the account. Try again later.';
}

interface Props {
  api: StaffApi;
  onCreated: (staff: StaffListItem) => void;
}

export function CreateStaffForm({ api, onCreated }: Props) {
  const [values, setValues] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function change(changed: Partial<CreateStaffRequest>) {
    setValues((v) => ({ ...v, ...changed }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onCreated(await api.createStaff(values));
      setValues(EMPTY);
    } catch (e) {
      setError(explain(e));
    }
    setBusy(false);
  }

  return (
    <form className="panel" onSubmit={submit} aria-label="New account">
      <h3>New account</h3>
      {error && <p role="alert">{error}</p>}
      <div className="fields">
        {' '}
        <p>
          <label>
            Name{' '}
            <input
              required
              maxLength={200}
              value={values.name}
              onChange={(e) => change({ name: e.target.value })}
            />
          </label>
        </p>
        <p>
          <label>
            Email{' '}
            <input
              type="email"
              autoComplete="off"
              required
              value={values.email}
              onChange={(e) => change({ email: e.target.value })}
            />
          </label>
        </p>
        <p>
          <label>
            Role{' '}
            <select value={values.role} onChange={(e) => change({ role: e.target.value as Role })}>
              {ROLES.map((role) => (
                <option key={role}>{role}</option>
              ))}
            </select>
          </label>
        </p>
        <p>
          <label>
            Password (at least 8 characters){' '}
            <input
              type="password"
              autoComplete="new-password"
              required
              minLength={8}
              value={values.password}
              onChange={(e) => change({ password: e.target.value })}
            />
          </label>
        </p>
      </div>{' '}
      <button className="primary" disabled={busy}>
        Create account
      </button>
    </form>
  );
}
