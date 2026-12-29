import type { StaffListItem } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { StaffApi } from '../api/client';

export function StaffPage({ api }: { api: StaffApi }) {
  const [staff, setStaff] = useState<StaffListItem[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    api
      .listStaff()
      .then(setStaff)
      .catch(() => setFailed(true));
  }, [api]);

  return (
    <>
      <h2>Staff accounts</h2>
      {failed && <p role="alert">Could not load the staff list. Try again later.</p>}
      {!failed && !staff && <p>Loading…</p>}
      {staff && (
        <table>
          <thead>
            <tr>
              <th scope="col">Name</th>
              <th scope="col">Email</th>
              <th scope="col">Role</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {staff.map((s) => (
              <tr key={s.id}>
                <td>{s.name}</td>
                <td>{s.email}</td>
                <td>{s.role}</td>
                <td>{s.disabled ? 'Disabled' : 'Active'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
