import type {
  AppointmentListItem,
  DailyCounts,
  DoctorListItem,
  FreeSlots as Slots,
} from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import type { StaffApi } from '../api/client';
import { explainChangeError } from '../changeError';
import { AffectedAppointments } from '../components/AffectedAppointments';
import { formatClinicTime, toClinicTime } from '../clinicTime';
import { BookingFlow } from '../components/BookingFlow';
import type { ChosenPatient } from '../components/BookingFlow';
import { FreeSlots } from '../components/FreeSlots';
import type { PickedSlot } from '../components/FreeSlots';
import { SlotFields, toRequest } from '../components/SlotFields';
import type { Slot } from '../components/SlotFields';

interface Day {
  date: string;
  /** null when the day could not be loaded. */
  appointments: AppointmentListItem[] | null;
  doctors: DoctorListItem[];
  /** null when they could not be loaded. */
  freeSlots: Slots['doctors'] | null;
  /** null when they could not be loaded, or for staff who do not see them. */
  counts: DailyCounts | null;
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

interface Props {
  api: StaffApi;
  /** The manager's counts, which the API gives to an ADMIN only. */
  showCounts: boolean;
}

/** One day of all doctors: today when it opens. */
export function AppointmentsPage({ api, showCounts }: Props) {
  const [date, setDate] = useState(() => toClinicTime(Date.now()).date);
  const [day, setDay] = useState<Day | null>(null);
  const [version, setVersion] = useState(0);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [booking, setBooking] = useState<PickedSlot | null>(null);
  /** Kept while another free time is chosen for them. */
  const [chosen, setChosen] = useState<ChosenPatient | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<string | null>(null);

  useEffect(() => {
    if (!date) return;
    let current = true; // a slow answer for an earlier date must not replace this one
    Promise.all([
      api.listAppointments(date),
      api.listDoctors(),
      // The day can be worked with even when one of these two fails.
      api.readFreeSlots(date).catch(() => null),
      showCounts ? api.readDailyCounts(date).catch(() => null) : null,
    ])
      .then(
        ([appointments, doctors, free, counts]) =>
          current &&
          setDay({ date, appointments, doctors, freeSlots: free?.doctors ?? null, counts }),
      )
      .catch(
        () =>
          current &&
          setDay({ date, appointments: null, doctors: [], freeSlots: null, counts: null }),
      );
    return () => {
      current = false;
    };
  }, [api, date, version, showCounts]);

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

  if (booking) {
    return (
      <>
        <h2>Book appointment</h2>
        <p>
          <button
            onClick={() => {
              setBooking(null);
              setDay(null); // the rows and free times are out of date until the reload is done
              start(null);
            }}
          >
            Back to the day
          </button>
        </p>
        <BookingFlow api={api} slot={booking} chosen={chosen} onChosen={setChosen} />
      </>
    );
  }

  return (
    <>
      <h2>Appointments</h2>
      <p className="row">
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
        <button className="primary" onClick={reload}>
          Refresh
        </button>
      </p>
      {chosen && (
        <p className="note">
          Pick a free time for{' '}
          <strong>
            {chosen.patient.first_name} {chosen.patient.last_name}, born{' '}
            {chosen.patient.date_of_birth}
          </strong>{' '}
          <button onClick={() => setChosen(null)}>Stop booking</button>
        </p>
      )}
      {done && <p role="status">{done}</p>}
      {refusal && <p role="alert">{refusal}</p>}
      {date && !shown && <p>Loading…</p>}
      {shown && !shown.appointments && (
        <p role="alert">Could not load the appointments. Try again later.</p>
      )}
      {showCounts && shown?.appointments && !shown.counts && (
        <p role="alert">Could not load the counts. Try again later.</p>
      )}
      {shown?.counts && shown.appointments && (
        <section aria-label="Daily counts">
          <ul className="counts">
            <li>Appointments: {shown.counts.appointments}</li>
            <li>Cancellations: {shown.counts.cancellations}</li>
            <li>Late cancellations: {shown.counts.late_cancellations}</li>
            <li>Reminders queued: {shown.counts.reminders_queued}</li>
          </ul>
        </section>
      )}
      {shown?.appointments?.length === 0 && <p>No appointments on this day.</p>}
      {!!shown?.appointments?.length && (
        <div className="panel table-scroll">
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
                  <tr key={a.id} className={a.status === 'cancelled' ? 'cancelled' : undefined}>
                    <td>{toClinicTime(a.starts_at).time}</td>
                    <td className="short">{a.length_minutes} min</td>
                    <td className="name">{a.patient_name}</td>
                    <td className="name">{a.doctor_name}</td>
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
                            className="danger"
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
        </div>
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
      {shown?.appointments && !shown.freeSlots && (
        <p role="alert">Could not load the free times. Try again later.</p>
      )}
      {shown?.appointments && shown.freeSlots && (
        <FreeSlots doctors={shown.freeSlots} disabled={busy} onPick={setBooking} />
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
      submitStyle="danger"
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
  submitStyle?: 'primary' | 'danger';
  busy: boolean;
  onSubmit: () => void;
  onClose: () => void;
  children: ReactNode;
}

function ChangeForm({
  title,
  submitLabel,
  submitStyle = 'primary',
  busy,
  onSubmit,
  onClose,
  children,
}: ChangeFormProps) {
  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit();
  }

  return (
    <form className="panel" onSubmit={submit} aria-label={title}>
      <h3>{title}</h3>
      {children}
      <button className={submitStyle} disabled={busy}>
        {submitLabel}
      </button>{' '}
      <button type="button" disabled={busy} onClick={onClose}>
        Close
      </button>
    </form>
  );
}
