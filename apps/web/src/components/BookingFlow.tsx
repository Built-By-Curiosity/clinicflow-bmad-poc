import type { DoctorListItem, PatientListItem, PatientSearch } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { StaffApi } from '../api/client';
import { explainChangeError } from '../changeError';
import { formatClinicTime, toClinicTime } from '../clinicTime';
import { FindPatient } from './FindPatient';
import type { PickedSlot } from './FreeSlots';
import { RegisterPatient } from './RegisterPatient';
import { SlotFields, toRequest } from './SlotFields';
import type { Slot } from './SlotFields';

/** Who the booking is for. */
export interface ChosenPatient {
  patient: PatientListItem;
  /** Just registered: their first visit takes 30 minutes (D-8). */
  isNew: boolean;
}

type Step =
  | { name: 'find' }
  | { name: 'register'; searched: PatientSearch }
  | ({ name: 'book' } & ChosenPatient);

interface Props {
  api: StaffApi;
  /** Fills in the doctor, date and start. */
  slot?: PickedSlot;
  /** Skips the search, for a patient who was chosen before the time. */
  chosen?: ChosenPatient | null;
  /** Told who was chosen, and null once they are booked or dropped. */
  onChosen?: (chosen: ChosenPatient | null) => void;
}

/** Find the caller or register them, then book. */
export function BookingFlow({ api, slot, chosen, onChosen }: Props) {
  const [step, setStep] = useState<Step>(chosen ? { name: 'book', ...chosen } : { name: 'find' });
  const [picked, setPicked] = useState(slot);

  function choose(next: ChosenPatient) {
    setStep({ name: 'book', ...next });
    onChosen?.(next);
  }
  const pick = (patient: PatientListItem) => choose({ patient, isNew: false });

  return (
    <>
      {picked && step.name !== 'book' && (
        <p className="note">
          Picked: {picked.doctorName}, {formatClinicTime(picked.startsAt)}
        </p>
      )}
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
          onRegistered={(patient) => choose({ patient, isNew: true })}
          onPickExisting={pick}
          onBack={() => setStep({ name: 'find' })}
        />
      )}
      {step.name === 'book' && (
        <BookingForm
          api={api}
          patient={step.patient}
          isNew={step.isNew}
          picked={picked}
          onBooked={() => {
            setPicked(undefined); // taken now, so it must not be filled in for the next patient
            onChosen?.(null);
          }}
          onOtherPatient={() => {
            setStep({ name: 'find' });
            onChosen?.(null);
          }}
        />
      )}
    </>
  );
}

interface BookingFormProps extends ChosenPatient {
  api: StaffApi;
  picked?: PickedSlot;
  onBooked: () => void;
  onOtherPatient: () => void;
}

function BookingForm({ api, patient, isNew, picked, onBooked, onOtherPatient }: BookingFormProps) {
  const [doctors, setDoctors] = useState<DoctorListItem[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [slot, setSlot] = useState<Slot>(() => ({
    doctorId: picked ? String(picked.doctorId) : '',
    ...(picked ? toClinicTime(picked.startsAt) : { date: '', time: '' }),
    length: isNew ? 30 : 15,
  }));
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
      onBooked();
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
        <form className="panel" onSubmit={submit} aria-label="Book appointment">
          <SlotFields doctors={doctors} slot={slot} onChange={setSlot} />
          <button className="primary" disabled={busy}>
            Book
          </button>
        </form>
      )}
      {booked && <p role="status">{booked}</p>}
      {refusal && <p role="alert">{refusal}</p>}
    </>
  );
}
