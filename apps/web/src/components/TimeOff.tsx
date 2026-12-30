import type { TimeOffItem } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { StaffApi } from '../api/client';
import { explainChangeError } from '../changeError';
import { formatClinicTime, fromClinicTime } from '../clinicTime';

interface Props {
  api: StaffApi;
  doctorId: number;
  busy: boolean;
  setBusy: (busy: boolean) => void;
  /** Time off was, or may have been, added or removed. */
  onChanged: () => void;
}

/** From a date and time field: 2026-01-05T08:00, read as clinic time. */
function toInstant(local: string): string {
  const [date = '', time = ''] = local.split('T');
  return fromClinicTime(date, time);
}

export function TimeOff({ api, doctorId, busy, setBusy, onChanged }: Props) {
  const [blocks, setBlocks] = useState<TimeOffItem[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [version, setVersion] = useState(0);
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [done, setDone] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    api
      .listTimeOff(doctorId)
      .then((found) => {
        if (!current) return;
        setBlocks(found);
        setFailed(false);
      })
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [api, doctorId, version]);

  async function change(send: () => Promise<unknown>, action: string, hint: string) {
    setBusy(true);
    setDone(null);
    setRefusal(null);
    try {
      await send();
      setDone(`Time off ${action}.`);
    } catch (e) {
      const whatNext = 'Check the time off listed here before you try it again.';
      setRefusal(explainChangeError(e, action, hint, whatNext));
    }
    // Also after a failure: the change may have been saved, or a colleague made one.
    setVersion((v) => v + 1);
    onChanged();
    setBusy(false);
  }

  function add(event: FormEvent) {
    event.preventDefault();
    void change(
      async () => {
        await api.addTimeOff(doctorId, { starts_at: toInstant(start), ends_at: toInstant(end) });
        setStart('');
        setEnd('');
      },
      'added',
      'the end must be after the start',
    );
  }

  return (
    <section className="panel" aria-label="Time off">
      <h3>Time off</h3>
      {failed && <p role="alert">Could not load the time off. Try again later.</p>}
      {!failed && !blocks && <p>Loading…</p>}
      {blocks?.length === 0 && <p>No time off planned.</p>}
      {!!blocks?.length && (
        <ul className="time-off">
          {blocks.map((block) => {
            const period = `${formatClinicTime(block.starts_at)} to ${formatClinicTime(block.ends_at)}`;
            return (
              <li key={block.id}>
                {period}{' '}
                <button
                  disabled={busy}
                  aria-label={`Remove time off ${period}`}
                  onClick={() =>
                    change(() => api.removeTimeOff(doctorId, block.id), 'removed', 'try again')
                  }
                >
                  Remove
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <form onSubmit={add} aria-label="Add time off">
        <fieldset className="row" disabled={busy}>
          <label>
            From{' '}
            <input
              type="datetime-local"
              required
              value={start}
              onChange={(e) => setStart(e.target.value)}
            />
          </label>{' '}
          <label>
            Until{' '}
            <input
              type="datetime-local"
              required
              value={end}
              onChange={(e) => setEnd(e.target.value)}
            />
          </label>{' '}
          <button className="primary">Add time off</button>
        </fieldset>
      </form>
      {done && <p role="status">{done}</p>}
      {refusal && <p role="alert">{refusal}</p>}
    </section>
  );
}
