import type { DoctorListItem, PatientListItem, PatientSearch } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { StaffApi } from '../api/client';
import { explainChangeError } from '../changeError';
import { formatClinicTime } from '../clinicTime';
import { FindPatient } from '../components/FindPatient';
import { RegisterPatient } from '../components/RegisterPatient';
import { SlotFields, toRequest } from '../components/SlotFields';
import type { Slot } from '../components/SlotFields';

type Step =
  | { name: 'find' }
  | { name: 'register'; searched: PatientSearch }
  | { name: 'book'; patient: PatientListItem; isNew: boolean };

/** Find the caller or register them, then book. */
export function BookingPage({ api }: { api: StaffApi }) {
  const [step, setStep] = useState<Step>({ name: 'find' });
  const pick = (patient: PatientListItem) => setStep({ name: 'book', patient, isNew: false });

  return (
    <>
      <h2>Book appointment</h2>
      {step.name === 'find' && (
        <FindPatient
          api={api}
          onPick={pick}
          onRegister={(searched) => setStep({ name: 'register', searched })}
        />
      )}
      {step.name === 'register' && (
        <RegisterPatient
          api={api}
          searched={step.searched}
          onRegistered={(patient) => setStep({ name: 'book', patient, isNew: true })}
          onPickExisting={pick}
          onBack={() => setStep({ name: 'find' })}
        />
      )}
      {step.name === 'book' && (
        <BookingForm
          api={api}
          patient={step.patient}
          isNew={step.isNew}
          onOtherPatient={() => setStep({ name: 'find' })}
        />
      )}
    </>
  );
}

interface BookingFormProps {
  api: StaffApi;
  patient: PatientListItem;
  /** Just registered: their first visit takes 30 minutes (D-8). */
  isNew: boolean;
  onOtherPatient: () => void;
}

function BookingForm({ api, patient, isNew, onOtherPatient }: BookingFormProps) {
  const [doctors, setDoctors] = useState<DoctorListItem[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [slot, setSlot] = useState<Slot>({
    doctorId: '',
    date: '',
    time: '',
    length: isNew ? 30 : 15,
  });
  const [busy, setBusy] = useState(false);
  const [booked, setBooked] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<string | null>(null);
  const patientName = `${patient.first_name} ${patient.last_name}`;

  useEffect(() => {
    api
      .listDoctors()
      .then(setDoctors)
      .catch(() => setFailed(true));
  }, [api]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const doctor = doctors?.find((d) => d.id === Number(slot.doctorId));
    if (!doctor) return;
    setBusy(true);
    setBooked(null);
    setRefusal(null);
    try {
      const appointment = await api.bookAppointment({
        patient_id: patient.id,
        ...toRequest(slot),
      });
      setBooked(
        `Booked: ${patientName} with ${doctor.name}, ` +
          `${formatClinicTime(appointment.starts_at)}, ${appointment.length_minutes} minutes.`,
      );
    } catch (e) {
      setRefusal(explainChangeError(e, 'booked', 'check the date and time'));
    }
    setBusy(false);
  }

  return (
    <>
      <p>
        {isNew ? 'Registered' : 'Patient'}:{' '}
        <strong>
          {patientName}, born {patient.date_of_birth}
        </strong>{' '}
        <button disabled={busy} onClick={onOtherPatient}>
          Choose another patient
        </button>
      </p>
      {failed && <p role="alert">Could not load the doctors. Try again later.</p>}
      {!failed && !doctors && <p>Loading…</p>}
      {doctors && (
        <form onSubmit={submit} aria-label="Book appointment">
          <SlotFields doctors={doctors} slot={slot} onChange={setSlot} />
          <button disabled={busy}>Book</button>
        </form>
      )}
      {booked && <p role="status">{booked}</p>}
      {refusal && <p role="alert">{refusal}</p>}
    </>
  );
}
