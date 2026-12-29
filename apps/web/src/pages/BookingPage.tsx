import type { DoctorListItem, PatientListItem } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { ApiError } from '../api/client';
import type { StaffApi } from '../api/client';
import { formatClinicTime, fromClinicTime } from '../clinicTime';

interface Lists {
  patients: PatientListItem[];
  doctors: DoctorListItem[];
}

const patientName = (p: PatientListItem) => `${p.first_name} ${p.last_name}`;

function explain(error: unknown): string {
  // RangeError: the date could not be read, so nothing was sent.
  const refused = error instanceof ApiError && error.status < 500;
  if (refused || error instanceof RangeError) {
    const reason = error instanceof ApiError ? error.reason : null;
    return `Not booked: ${reason ?? 'check the date and time'}.`;
  }
  return (
    'The booking could not be confirmed, and it may have been saved. ' +
    'Try it again: "doctor busy" then means it probably was.'
  );
}

export function BookingPage({ api }: { api: StaffApi }) {
  const [lists, setLists] = useState<Lists | null>(null);
  const [failed, setFailed] = useState(false);
  const [patientId, setPatientId] = useState('');
  const [doctorId, setDoctorId] = useState('');
  const [date, setDate] = useState('');
  const [time, setTime] = useState('');
  const [length, setLength] = useState<15 | 30>(15);
  const [busy, setBusy] = useState(false);
  const [booked, setBooked] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.listPatients(), api.listDoctors()])
      .then(([patients, doctors]) => setLists({ patients, doctors }))
      .catch(() => setFailed(true));
  }, [api]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const patient = lists?.patients.find((p) => p.id === Number(patientId));
    const doctor = lists?.doctors.find((d) => d.id === Number(doctorId));
    if (!patient || !doctor) return;
    setBusy(true);
    setBooked(null);
    setRefusal(null);
    try {
      const appointment = await api.bookAppointment({
        patient_id: patient.id,
        doctor_id: doctor.id,
        starts_at: fromClinicTime(date, time),
        length_minutes: length,
      });
      setBooked(
        `Booked: ${patientName(patient)} with ${doctor.name}, ` +
          `${formatClinicTime(appointment.starts_at)}, ${appointment.length_minutes} minutes.`,
      );
    } catch (e) {
      setRefusal(explain(e));
    }
    setBusy(false);
  }

  return (
    <>
      <h2>Book appointment</h2>
      {failed && <p role="alert">Could not load patients and doctors. Try again later.</p>}
      {!failed && !lists && <p>Loading…</p>}
      {lists && (
        <form onSubmit={submit} aria-label="Book appointment">
          <p>
            <label>
              Patient{' '}
              <select required value={patientId} onChange={(e) => setPatientId(e.target.value)}>
                <option value="">Choose…</option>
                {lists.patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.last_name}, {p.first_name} (born {p.date_of_birth})
                  </option>
                ))}
              </select>
            </label>
          </p>
          <p>
            <label>
              Doctor{' '}
              <select required value={doctorId} onChange={(e) => setDoctorId(e.target.value)}>
                <option value="">Choose…</option>
                {lists.doctors.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </label>
          </p>
          <p>
            <label>
              Date{' '}
              <input type="date" required value={date} onChange={(e) => setDate(e.target.value)} />
            </label>
          </p>
          <p>
            <label>
              Start (clinic time, every 15 minutes){' '}
              <input
                type="time"
                required
                step={15 * 60}
                value={time}
                onChange={(e) => setTime(e.target.value)}
              />
            </label>
          </p>
          <p>
            <label>
              Length{' '}
              <select value={length} onChange={(e) => setLength(e.target.value === '30' ? 30 : 15)}>
                <option value={15}>15 minutes (standard)</option>
                <option value={30}>30 minutes (new patient)</option>
              </select>
            </label>
          </p>
          <button disabled={busy}>Book</button>
        </form>
      )}
      {booked && <p role="status">{booked}</p>}
      {refusal && <p role="alert">{refusal}</p>}
    </>
  );
}
