import type { StaffListItem } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { StaffApi } from '../api/client';
import { CreateStaffForm } from './CreateStaffForm';

interface Props {
  api: StaffApi;
  /** The logged-in ADMIN, who cannot disable their own account. */
  myId: number;
}

export function StaffPage({ api, myId }: Props) {
  const [staff, setStaff] = useState<StaffListItem[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [disableError, setDisableError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listStaff()
      .then(setStaff)
      .catch(() => setFailed(true));
  }, [api]);

  function add(created: StaffListItem) {
    setStaff((list) =>
      [...(list ?? []), created].sort((a, b) => a.name.localeCompare(b.name) || a.id - b.id),
    );
  }

  async function disable(target: StaffListItem) {
    const question = `Disable ${target.name} (${target.email})? They can no longer log in, and this cannot be undone.`;
    if (!window.confirm(question)) return;
    setDisableError(null);
    try {
      const disabled = await api.disableStaff(target.id);
      setStaff((list) => (list ?? []).map((s) => (s.id === disabled.id ? disabled : s)));
    } catch {
      setDisableError(`Could not disable ${target.name}. Try again later.`);
    }
  }

  return (
    <>
      <h2>Staff accounts</h2>
      {failed && <p role="alert">Could not load the staff list. Try again later.</p>}
      {!failed && !staff && <p>Loading…</p>}
      {disableError && <p role="alert">{disableError}</p>}
      {staff && (
        <div className="panel table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Email</th>
                <th scope="col">Role</th>
                <th scope="col">Status</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
            <tbody>
              {staff.map((s) => (
                <tr key={s.id}>
                  <td>{s.name}</td>
                  <td>{s.email}</td>
                  <td>{s.role}</td>
                  <td>{s.disabled ? 'Disabled' : 'Active'}</td>
                  <td>
                    {!s.disabled && s.id !== myId && (
                      <button
                        className="danger"
                        onClick={() => disable(s)}
                        aria-label={`Disable ${s.name} (${s.email})`}
                      >
                        Disable
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {staff && <CreateStaffForm api={api} onCreated={add} />}
    </>
  );
}
