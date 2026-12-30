import type { DoctorListItem, LoginResponse } from '@clinicflow/api-types';
import { useEffect, useState } from 'react';
import type { StaffApi } from '../api/client';
import { AffectedAppointments } from '../components/AffectedAppointments';
import { TimeOff } from '../components/TimeOff';
import { WeekForm } from '../components/WeekForm';

interface Props {
  api: StaffApi;
  me: LoginResponse['staff'];
}

/** A doctor sees their own hours and time off; an ADMIN picks a doctor first. */
export function AvailabilityPage({ api, me }: Props) {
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
      <h2>Availability</h2>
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
        <DoctorAvailability
          key={doctorId}
          api={api}
          doctorId={doctorId}
          busy={busy}
          setBusy={setBusy}
        />
      )}
    </>
  );
}

interface DoctorAvailabilityProps {
  api: StaffApi;
  doctorId: number;
  busy: boolean;
  setBusy: (busy: boolean) => void;
}

function DoctorAvailability(props: DoctorAvailabilityProps) {
  // Counts the changes, so that the list of affected appointments follows them.
  const [version, setVersion] = useState(0);
  const changed = () => setVersion((v) => v + 1);
  return (
    <>
      <WeekForm {...props} onChanged={changed} />
      <TimeOff {...props} onChanged={changed} />
      <AffectedAppointments api={props.api} doctorId={props.doctorId} version={version} />
    </>
  );
}
