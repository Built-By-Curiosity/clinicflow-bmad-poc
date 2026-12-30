import type { DoctorDay } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { StaffApi } from '../api/client';
import { toClinicTime } from '../clinicTime';

interface Props {
  api: StaffApi;
  /** The logged-in doctor. */
  myId: number;
}

/** A new-patient visit takes 30 minutes and a standard one 15 (D-8). */
const visitType = (minutes: number) => (minutes === 30 ? 'New patient' : 'Standard');

/** The doctor's booked appointments for the clinic's today. */
export function MyDayPage({ api, myId }: Props) {
  const [day, setDay] = useState<DoctorDay | null>(null);
  const [failed, setFailed] = useState(false);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let current = true;
    api
      .readDoctorDay(myId)
      .then((found) => {
        if (!current) return;
        setDay(found);
        setFailed(false);
      })
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [api, myId, version]);

  return (
    <>
      <h2>My day</h2>
      <p>
        {!failed && day && `Today, ${day.date} `}
        <button className="primary" onClick={() => setVersion((v) => v + 1)}>
          Refresh
        </button>
      </p>
      {failed && <p role="alert">Could not load your day. Try again later.</p>}
      {!failed && !day && <p>Loading…</p>}
      {!failed && day?.appointments.length === 0 && <p>No appointments today.</p>}
      {!failed && !!day?.appointments.length && (
        <div className="panel table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Start</th>
                <th scope="col">Patient</th>
                <th scope="col">Visit</th>
                <th scope="col">Reason given at registration</th>
              </tr>
            </thead>
            <tbody>
              {day.appointments.map((a) => (
                <tr key={a.id}>
                  <td>{toClinicTime(a.starts_at).time}</td>
                  <td>{a.patient_name}</td>
                  <td>
                    {visitType(a.length_minutes)}, {a.length_minutes} min
                  </td>
                  <td>{a.reason_for_visit ?? 'Not recorded'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
