import type { PatientListItem, PatientSearch, RegisterPatientRequest } from '@clinicflow/api-types';
import { useState } from 'react';
import type { FormEvent } from 'react';
import type { StaffApi } from '../api/client';
import { ApiError } from '../api/client';
import { explainChangeError } from '../changeError';
import { PatientTable } from './PatientTable';

type Answers = Omit<RegisterPatientRequest, 'confirm_duplicate'>;

interface Field {
  name: keyof Answers;
  label: string;
  maxLength?: number;
  type?: 'date' | 'tel' | 'email';
  optional?: boolean;
}

/** In the order of the owner's list (D-11). */
const FIELDS: readonly Field[] = [
  { name: 'first_name', label: 'First name', maxLength: 100 },
  { name: 'last_name', label: 'Last name', maxLength: 100 },
  { name: 'date_of_birth', label: 'Date of birth', type: 'date' },
  { name: 'phone', label: 'Phone', type: 'tel', maxLength: 40 },
  { name: 'reason_for_visit', label: 'Reason for visit', maxLength: 500 },
  { name: 'allergies', label: 'Allergies (or "none known")', maxLength: 1000 },
  { name: 'emergency_contact_name', label: 'Emergency contact name', maxLength: 200 },
  { name: 'emergency_contact_phone', label: 'Emergency contact phone', type: 'tel', maxLength: 40 },
  { name: 'email', label: 'Email', type: 'email', maxLength: 254, optional: true },
  { name: 'address', label: 'Address', maxLength: 500, optional: true },
  { name: 'current_medications', label: 'Current medications', maxLength: 1000, optional: true },
  { name: 'known_conditions', label: 'Known conditions', maxLength: 1000, optional: true },
];

/** A likely duplicate: what was sent, and the patients it matched. */
interface Warning {
  answers: Answers;
  matches: PatientListItem[];
}

interface Props {
  api: StaffApi;
  searched: PatientSearch;
  onRegistered: (patient: PatientListItem) => void;
  /** The patient turned out to be registered already. */
  onPickExisting: (patient: PatientListItem) => void;
  onBack: () => void;
}

export function RegisterPatient({ api, searched, onRegistered, onPickExisting, onBack }: Props) {
  const [busy, setBusy] = useState(false);
  const [warning, setWarning] = useState<Warning | null>(null);
  const [refusal, setRefusal] = useState<string | null>(null);

  async function register(answers: Answers, confirmDuplicate: boolean) {
    setBusy(true);
    setWarning(null);
    setRefusal(null);
    try {
      onRegistered(await api.registerPatient({ ...answers, confirm_duplicate: confirmDuplicate }));
    } catch (e) {
      if (e instanceof ApiError && e.matches.length > 0) {
        setWarning({ answers, matches: e.matches });
      } else {
        const hint = 'check the phone numbers, the email and the date of birth';
        const whatNext = 'Press Register again: if it was saved, you will see the patient.';
        setRefusal(explainChangeError(e, 'registered', hint, whatNext));
      }
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const answers = Object.fromEntries(new FormData(event.currentTarget)) as unknown as Answers;
    void register(answers, false);
  }

  return (
    <form
      className="panel"
      onSubmit={submit}
      // The warning is about the answers as they were sent, so an edit needs a new check.
      onChange={() => setWarning(null)}
      aria-label="Register patient"
    >
      <h3>Register a new patient</h3>
      <fieldset className="fields" disabled={busy}>
        {FIELDS.map(({ name, label, optional, type = 'text', maxLength }) => (
          <p key={name}>
            <label>
              {label}
              {optional && ' (optional)'}{' '}
              <input
                name={name}
                type={type}
                min={type === 'date' ? '1900-01-01' : undefined}
                required={!optional}
                maxLength={maxLength}
                defaultValue={name in searched ? (searched[name as keyof PatientSearch] ?? '') : ''}
                autoComplete="off"
              />
            </label>
          </p>
        ))}
      </fieldset>
      {warning && (
        <div role="alert" className="warning">
          <p>A patient with this name and date of birth is already registered:</p>
          <PatientTable patients={warning.matches} onPick={onPickExisting} />
          <button type="button" onClick={() => register(warning.answers, true)}>
            Register anyway
          </button>
        </div>
      )}
      {refusal && <p role="alert">{refusal}</p>}
      <button className="primary" disabled={busy}>
        Register
      </button>{' '}
      <button type="button" disabled={busy} onClick={onBack}>
        Back to search
      </button>
    </form>
  );
}
