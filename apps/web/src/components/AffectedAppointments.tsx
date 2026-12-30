import type { AppointmentListItem } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { StaffApi } from '../api/client';
import { formatClinicTime } from '../clinicTime';

interface Props {
  api: StaffApi;
  /** Leave out for all doctors. */
  doctorId?: number;
  /** Loads the list again when it changes. */
  version: number;
  /** Offers a button that shows the appointment's day. */
  onShowDay?: (appointment: AppointmentListItem) => void;
}

/** Booked appointments that no longer fit their doctor's hours or time off (E03-REQ-11). */
export function AffectedAppointments({ api, doctorId, version, onShowDay }: Props) {
  const [appointments, setAppointments] = useState<AppointmentListItem[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let current = true; // a slow earlier answer must not replace a newer one
    api
      .listOutsideAvailability(doctorId)
      .then((found) => {
        if (!current) return;
        setAppointments(found);
        setFailed(false);
      })
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [api, doctorId, version]);

  return (
    <section className="panel" aria-label="Booked outside availability">
      <h3>Booked outside availability</h3>
      {failed && (
        <p role="alert">Could not load the appointments outside availability. Try again later.</p>
      )}
      {!failed && !appointments && <p>Loading…</p>}
      {!failed && appointments?.length === 0 && <p>None.</p>}
      {!failed && !!appointments?.length && (
        <>
          <p>
            These stay booked, but the doctor is not available then. The front desk can move or
            cancel them on the Appointments page.
          </p>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Start</th>
                  <th scope="col">Length</th>
                  <th scope="col">Patient</th>
                  <th scope="col">Doctor</th>
                  {onShowDay && <th scope="col">Action</th>}
                </tr>
              </thead>
              <tbody>
                {appointments.map((a) => (
                  <tr key={a.id}>
                    <td>{formatClinicTime(a.starts_at)}</td>
                    <td className="short">{a.length_minutes} min</td>
                    <td className="name">{a.patient_name}</td>
                    <td className="name">{a.doctor_name}</td>
                    {onShowDay && (
                      <td>
                        <button
                          onClick={() => onShowDay(a)}
                          aria-label={`Show the day of ${a.patient_name}, ${formatClinicTime(a.starts_at)}`}
                        >
                          Show day
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
