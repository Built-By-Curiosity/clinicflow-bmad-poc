import type { AppointmentListItem, DoctorListItem } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import type { StaffApi } from '../api/client';
import { explainChangeError } from '../changeError';
import { AffectedAppointments } from '../components/AffectedAppointments';
import { formatClinicTime, toClinicTime } from '../clinicTime';
import { SlotFields, toRequest } from '../components/SlotFields';
import type { Slot } from '../components/SlotFields';

interface Day {
  date: string;
  /** null when the day could not be loaded. */
  appointments: AppointmentListItem[] | null;
  doctors: DoctorListItem[];
}

/** The appointment being changed and how. */
interface Editing {
  id: number;
  action: 'reschedule' | 'cancel';
}

function statusText(a: AppointmentListItem): string {
  if (a.status === 'booked') return 'Booked';
  return `Cancelled${a.cancelled_late ? ' late' : ''}: ${a.cancel_reason}`;
}

export function AppointmentsPage({ api }: { api: StaffApi }) {
  const [date, setDate] = useState(() => toClinicTime(Date.now()).date);
  const [day, setDay] = useState<Day | null>(null);
  const [version, setVersion] = useState(0);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<string | null>(null);

  useEffect(() => {
    if (!date) return;
    let current = true; // a slow answer for an earlier date must not replace this one
    Promise.all([api.listAppointments(date), api.listDoctors()])
      .then(([appointments, doctors]) => current && setDay({ date, appointments, doctors }))
      .catch(() => current && setDay({ date, appointments: null, doctors: [] }));
    return () => {
      current = false;
    };
  }, [api, date, version]);

  const reload = () => setVersion((v) => v + 1);

  function start(next: Editing | null) {
    setDone(null);
    setRefusal(null);
    setEditing(next);
    reload(); // a colleague may have changed it since the list was loaded
  }

  async function submit(change: Change) {
    setBusy(true);
    setRefusal(null);
    try {
      setDone(await change.save());
      setEditing(null);
      setDay(null); // the rows are out of date until the reload is done
    } catch (e) {
      setRefusal(explainChangeError(e, change.failedAction, change.hint));
    }
    reload();
    setBusy(false);
  }

  const shown = day?.date === date ? day : null;
  const selected = shown?.appointments?.find((a) => a.id === editing?.id);

  return (
    <>
      <h2>Appointments</h2>
      <p>
        <label>
          Day{' '}
          <input
            type="date"
            value={date}
            disabled={busy}
            onChange={(e) => {
              setDate(e.target.value);
              start(null);
            }}
          />
        </label>{' '}
        <button onClick={reload}>Refresh</button>
      </p>
      {done && <p role="status">{done}</p>}
      {refusal && <p role="alert">{refusal}</p>}
      {date && !shown && <p>Loading…</p>}
      {shown && !shown.appointments && (
        <p role="alert">Could not load the appointments. Try again later.</p>
      )}
      {shown?.appointments?.length === 0 && <p>No appointments on this day.</p>}
      {!!shown?.appointments?.length && (
        <table>
          <thead>
            <tr>
              <th scope="col">Start</th>
              <th scope="col">Length</th>
              <th scope="col">Patient</th>
              <th scope="col">Doctor</th>
              <th scope="col">Status</th>
              <th scope="col">Action</th>
            </tr>
          </thead>
          <tbody>
            {shown.appointments.map((a) => {
              const what = `${a.patient_name}, ${toClinicTime(a.starts_at).time}`;
              return (
                <tr key={a.id}>
                  <td>{toClinicTime(a.starts_at).time}</td>
                  <td>{a.length_minutes} min</td>
                  <td>{a.patient_name}</td>
                  <td>{a.doctor_name}</td>
                  <td>{statusText(a)}</td>
                  <td>
                    {a.status === 'booked' && (
                      <>
                        <button
                          disabled={busy}
                          onClick={() => start({ id: a.id, action: 'reschedule' })}
                          aria-label={`Reschedule ${what}`}
                        >
                          Reschedule
                        </button>{' '}
                        <button
                          disabled={busy}
                          onClick={() => start({ id: a.id, action: 'cancel' })}
                          aria-label={`Cancel ${what}`}
                        >
                          Cancel
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      {selected && editing?.action === 'reschedule' && (
        <RescheduleForm
          // Start over from the new values when a reload shows that the appointment has changed.
          key={`${selected.id} ${selected.doctor_id} ${selected.starts_at} ${selected.length_minutes}`}
          api={api}
          appointment={selected}
          doctors={shown?.doctors ?? []}
          busy={busy}
          onSubmit={submit}
          onClose={() => start(null)}
        />
      )}
      {selected && editing?.action === 'cancel' && (
        <CancelForm
          key={selected.id}
          api={api}
          appointment={selected}
          busy={busy}
          onSubmit={submit}
          onClose={() => start(null)}
        />
      )}
      <AffectedAppointments
        api={api}
        version={version}
        onShowDay={(a) => {
          if (busy) return;
          setDate(toClinicTime(a.starts_at).date);
          start(null);
        }}
      />
    </>
  );
}

interface Change {
  /** Sends the change and resolves to the message to show. */
  save: () => Promise<string>;
  failedAction: string;
  hint: string;
}

interface FormProps {
  api: StaffApi;
  appointment: AppointmentListItem;
  busy: boolean;
  onSubmit: (change: Change) => void;
  onClose: () => void;
}

function RescheduleForm({
  api,
  appointment,
  doctors,
  busy,
  onSubmit,
  onClose,
}: FormProps & { doctors: DoctorListItem[] }) {
  const [slot, setSlot] = useState<Slot>(() => ({
    // A disabled doctor is not in the list, so another one has to be chosen.
    doctorId: doctors.some((d) => d.id === appointment.doctor_id)
      ? String(appointment.doctor_id)
      : '',
    ...toClinicTime(appointment.starts_at),
    length: appointment.length_minutes === 30 ? 30 : 15,
  }));

  async function save(): Promise<string> {
    const moved = await api.rescheduleAppointment(appointment.id, toRequest(slot));
    const doctor = doctors.find((d) => d.id === moved.doctor_id)?.name;
    return (
      `Rescheduled: ${appointment.patient_name} with ${doctor}, ` +
      `${formatClinicTime(moved.starts_at)}, ${moved.length_minutes} minutes.`
    );
  }

  return (
    <ChangeForm
      title={`Reschedule ${appointment.patient_name}`}
      submitLabel="Save new time"
      busy={busy}
      onSubmit={() =>
        onSubmit({ save, failedAction: 'rescheduled', hint: 'check the date and time' })
      }
      onClose={onClose}
    >
      <SlotFields doctors={doctors} slot={slot} onChange={setSlot} />
    </ChangeForm>
  );
}

function CancelForm({ api, appointment, busy, onSubmit, onClose }: FormProps) {
  const [reason, setReason] = useState('');

  async function save(): Promise<string> {
    const cancelled = await api.cancelAppointment(appointment.id, reason);
    const when = formatClinicTime(cancelled.starts_at);
    const late = cancelled.cancelled_late ? ' This was a late cancellation.' : '';
    return `Cancelled: ${appointment.patient_name}, ${when}.${late}`;
  }

  return (
    <ChangeForm
      title={`Cancel ${appointment.patient_name}, ${formatClinicTime(appointment.starts_at)}`}
      submitLabel="Cancel appointment"
      busy={busy}
      onSubmit={() => onSubmit({ save, failedAction: 'cancelled', hint: 'give a reason' })}
      onClose={onClose}
    >
      <p>
        <label>
          Reason{' '}
          <input
            required
            maxLength={500}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </label>
      </p>
      <p>A cancellation cannot be undone.</p>
    </ChangeForm>
  );
}

interface ChangeFormProps {
  title: string;
  submitLabel: string;
  busy: boolean;
  onSubmit: () => void;
  onClose: () => void;
  children: ReactNode;
}

function ChangeForm({ title, submitLabel, busy, onSubmit, onClose, children }: ChangeFormProps) {
  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit();
  }

  return (
    <form onSubmit={submit} aria-label={title}>
      <h3>{title}</h3>
      {children}
      <button disabled={busy}>{submitLabel}</button>{' '}
      <button type="button" disabled={busy} onClick={onClose}>
        Close
      </button>
    </form>
  );
}
