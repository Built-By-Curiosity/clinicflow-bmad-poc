import type { DoctorListItem, PatientListItem } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { StaffApi } from '../api/client';
import { explainChangeError } from '../changeError';
import { formatClinicTime } from '../clinicTime';
import { SlotFields, toRequest } from '../components/SlotFields';
import type { Slot } from '../components/SlotFields';

interface Lists {
  patients: PatientListItem[];
  doctors: DoctorListItem[];
}

const patientName = (p: PatientListItem) => `${p.first_name} ${p.last_name}`;

export function BookingPage({ api }: { api: StaffApi }) {
  const [lists, setLists] = useState<Lists | null>(null);
  const [failed, setFailed] = useState(false);
  const [patientId, setPatientId] = useState('');
  const [slot, setSlot] = useState<Slot>({ doctorId: '', date: '', time: '', length: 15 });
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
    const doctor = lists?.doctors.find((d) => d.id === Number(slot.doctorId));
    if (!patient || !doctor) return;
    setBusy(true);
    setBooked(null);
    setRefusal(null);
    try {
      const appointment = await api.bookAppointment({
        patient_id: patient.id,
        ...toRequest(slot),
      });
      setBooked(
        `Booked: ${patientName(patient)} with ${doctor.name}, ` +
          `${formatClinicTime(appointment.starts_at)}, ${appointment.length_minutes} minutes.`,
      );
    } catch (e) {
      setRefusal(explainChangeError(e, 'booked', 'check the date and time'));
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
          <SlotFields doctors={lists.doctors} slot={slot} onChange={setSlot} />
          <button disabled={busy}>Book</button>
        </form>
      )}
      {booked && <p role="status">{booked}</p>}
      {refusal && <p role="alert">{refusal}</p>}
    </>
  );
}
