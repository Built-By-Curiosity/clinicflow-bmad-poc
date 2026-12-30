import type { DoctorListItem, RescheduleRequest } from '@clinicflow/api-types';
import { fromClinicTime } from '../clinicTime';

export interface Slot {
  doctorId: string;
  date: string;
  time: string;
  length: 15 | 30;
}

export function toRequest(slot: Slot): RescheduleRequest {
  return {
    doctor_id: Number(slot.doctorId),
    starts_at: fromClinicTime(slot.date, slot.time),
    length_minutes: slot.length,
  };
}

interface Props {
  doctors: DoctorListItem[];
  slot: Slot;
  onChange: (slot: Slot) => void;
}

/** Doctor, date, start and length: the parts of an appointment that can change. */
export function SlotFields({ doctors, slot, onChange }: Props) {
  return (
    <div className="fields">
      <p>
        <label>
          Doctor{' '}
          <select
            required
            value={slot.doctorId}
            onChange={(e) => onChange({ ...slot, doctorId: e.target.value })}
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
      <p>
        <label>
          Date{' '}
          <input
            type="date"
            required
            value={slot.date}
            onChange={(e) => onChange({ ...slot, date: e.target.value })}
          />
        </label>
      </p>
      <p>
        <label>
          Start (clinic time, every 15 minutes){' '}
          <input
            type="time"
            required
            step={15 * 60}
            value={slot.time}
            onChange={(e) => onChange({ ...slot, time: e.target.value })}
          />
        </label>
      </p>
      <p>
        <label>
          Length{' '}
          <select
            value={slot.length}
            onChange={(e) => onChange({ ...slot, length: e.target.value === '30' ? 30 : 15 })}
          >
            <option value={15}>15 minutes (standard)</option>
            <option value={30}>30 minutes (new patient)</option>
          </select>
        </label>
      </p>
    </div>
  );
}
