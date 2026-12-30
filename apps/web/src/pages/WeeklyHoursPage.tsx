import type { DoctorListItem, LoginResponse, WeeklySchedule } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { StaffApi } from '../api/client';
import { explainChangeError } from '../changeError';

/** The API counts weekdays from Monday, which is 0. */
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

interface Props {
  api: StaffApi;
  me: LoginResponse['staff'];
}

/** A doctor sees their own week; an ADMIN picks a doctor first. */
export function WeeklyHoursPage({ api, me }: Props) {
  const isDoctor = me.role === 'DOCTOR';
  const [doctors, setDoctors] = useState<DoctorListItem[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [pickedId, setPickedId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const doctorId = isDoctor ? me.id : pickedId;

  useEffect(() => {
    if (isDoctor) return;
    api
      .listDoctors()
      .then(setDoctors)
      .catch(() => setFailed(true));
  }, [api, isDoctor]);

  return (
    <>
      <h2>Weekly hours</h2>
      {failed && <p role="alert">Could not load the doctors. Try again later.</p>}
      {!isDoctor && !failed && !doctors && <p>Loading…</p>}
      {doctors && (
        <p>
          <label>
            Doctor{' '}
            <select
              value={pickedId ?? ''}
              disabled={busy}
              onChange={(e) => setPickedId(Number(e.target.value) || null)}
            >
              <option value="">Choose…</option>
              {doctors.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </label>
        </p>
      )}
      {doctorId !== null && (
        <WeekForm key={doctorId} api={api} doctorId={doctorId} busy={busy} setBusy={setBusy} />
      )}
    </>
  );
}

interface Row {
  key: number;
  weekday: number;
  start: string;
  end: string;
}

let lastKey = 0;
const newRow = (weekday: number, start: string, end: string): Row => ({
  key: ++lastKey,
  weekday,
  start,
  end,
});

function toRows({ ranges }: WeeklySchedule): Row[] {
  // The API sends 08:00:00.
  return ranges.map((r) => newRow(r.weekday, r.start_time.slice(0, 5), r.end_time.slice(0, 5)));
}

interface WeekFormProps {
  api: StaffApi;
  doctorId: number;
  busy: boolean;
  setBusy: (busy: boolean) => void;
}

function WeekForm({ api, doctorId, busy, setBusy }: WeekFormProps) {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [saved, setSaved] = useState(false);
  const [refusal, setRefusal] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    api
      .readWeeklyHours(doctorId)
      .then((week) => current && setRows(toRows(week)))
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [api, doctorId]);

  function edit(change: (rows: Row[]) => Row[]) {
    setSaved(false);
    setRefusal(null);
    setRows((current) => change(current ?? []));
  }

  const update = (key: number, changed: Partial<Row>) =>
    edit((all) => all.map((r) => (r.key === key ? { ...r, ...changed } : r)));

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setSaved(false);
    setRefusal(null);
    try {
      const ranges = (rows ?? []).map((r) => ({
        weekday: r.weekday,
        start_time: r.start,
        end_time: r.end,
      }));
      setRows(toRows(await api.saveWeeklyHours(doctorId, { ranges })));
      setSaved(true);
    } catch (e) {
      const hint =
        'each end must be after its start, and times on the same day must not overlap or touch';
      const whatNext = 'Press Save again: saving twice does no harm.';
      setRefusal(explainChangeError(e, 'saved', hint, whatNext));
    }
    setBusy(false);
  }

  if (failed) return <p role="alert">Could not load the hours. Try again later.</p>;
  if (!rows) return <p>Loading…</p>;
  return (
    <form onSubmit={submit} aria-label="Weekly hours">
      <p>Times are in clinic time. For a break, add two times on the same day.</p>
      <fieldset disabled={busy}>
        {rows.length === 0 && <p>No hours: appointments cannot be booked.</p>}
        {rows.length > 0 && (
          <table>
            <thead>
              <tr>
                <th scope="col">Day</th>
                <th scope="col">Start</th>
                <th scope="col">End</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r, index) => (
                <tr key={r.key}>
                  <td>
                    <select
                      aria-label={`Day, row ${index + 1}`}
                      value={r.weekday}
                      onChange={(e) => update(r.key, { weekday: Number(e.target.value) })}
                    >
                      {DAYS.map((day, weekday) => (
                        <option key={day} value={weekday}>
                          {day}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <input
                      type="time"
                      required
                      aria-label={`Start, row ${index + 1}`}
                      value={r.start}
                      onChange={(e) => update(r.key, { start: e.target.value })}
                    />
                  </td>
                  <td>
                    <input
                      type="time"
                      required
                      aria-label={`End, row ${index + 1}`}
                      value={r.end}
                      onChange={(e) => update(r.key, { end: e.target.value })}
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      aria-label={`Remove, row ${index + 1}`}
                      onClick={() => edit((all) => all.filter((other) => other.key !== r.key))}
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <button type="button" onClick={() => edit((all) => [...all, newRow(0, '', '')])}>
          Add hours
        </button>{' '}
        <button>Save</button>
      </fieldset>
      {saved && <p role="status">Weekly hours saved.</p>}
      {refusal && <p role="alert">{refusal}</p>}
    </form>
  );
}
