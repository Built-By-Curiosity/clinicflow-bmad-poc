import type { FreeSlots as Slots } from '@clinicflow/api-types';
import { toClinicTime } from '../clinicTime';

export interface PickedSlot {
  doctorId: number;
  doctorName: string;
  startsAt: string;
}

interface Props {
  doctors: Slots['doctors'];
  disabled: boolean;
  onPick: (slot: PickedSlot) => void;
}

/** Each doctor's free 15-minute starts; picking one starts a booking (E05-REQ-02, 03). */
export function FreeSlots({ doctors, disabled, onPick }: Props) {
  return (
    <section className="panel" aria-label="Free times">
      <h3>Free times</h3>
      <p>Pick a time to book it. A 30-minute visit also needs the next 15 minutes free.</p>
      {doctors.length === 0 && <p>No doctors.</p>}
      {doctors.map((d) => (
        <div key={d.doctor_id} className="doctor-times">
          <strong>{d.doctor_name}:</strong>{' '}
          {d.starts.length === 0 ? (
            'none'
          ) : (
            <div className="times">
              {d.starts.map((startsAt) => {
                const { time } = toClinicTime(startsAt);
                return (
                  <button
                    key={startsAt}
                    disabled={disabled}
                    aria-label={`Book ${time} with ${d.doctor_name}`}
                    onClick={() =>
                      onPick({ doctorId: d.doctor_id, doctorName: d.doctor_name, startsAt })
                    }
                  >
                    {time}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      ))}
    </section>
  );
}
