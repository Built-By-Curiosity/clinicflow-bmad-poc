import type { PatientListItem, PatientSearch } from '@clinicflow/api-types';
import { useState } from 'react';
import type { FormEvent } from 'react';
import type { StaffApi } from '../api/client';
import { ApiError } from '../api/client';
import { PatientTable } from './PatientTable';

interface Props {
  api: StaffApi;
  onPick: (patient: PatientListItem) => void;
  /** Called with what was searched for, so that it need not be typed again. */
  onRegister: (searched: PatientSearch) => void;
}

interface Result {
  searched: PatientSearch;
  patients: PatientListItem[];
}

export function FindPatient({ api, onPick, onRegister }: Props) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function find(event: FormEvent<HTMLFormElement>, hint: string) {
    event.preventDefault();
    const searched = Object.fromEntries(new FormData(event.currentTarget)) as PatientSearch;
    setBusy(true);
    setResult(null);
    setError(null);
    try {
      setResult({ searched, patients: await api.searchPatients(searched) });
    } catch (e) {
      const refused = e instanceof ApiError && e.status === 422;
      setError(refused ? `Not searched: ${hint}.` : 'Could not search. Try again later.');
    }
    setBusy(false);
  }

  return (
    <section className="panel">
      <h3>Find the patient</h3>
      <form
        className="row"
        onSubmit={(e) => find(e, 'check the last name and date of birth')}
        aria-label="Find by name"
      >
        <label>
          Last name <input name="last_name" required maxLength={100} autoComplete="off" />
        </label>{' '}
        <label>
          Date of birth <input name="date_of_birth" type="date" required />
        </label>{' '}
        <button className="primary" disabled={busy}>
          Find by name
        </button>
      </form>
      <p className="or">or</p>
      <form
        className="row"
        onSubmit={(e) => find(e, 'check the phone number')}
        aria-label="Find by phone"
      >
        <label>
          Phone <input name="phone" type="tel" required maxLength={40} autoComplete="off" />
        </label>{' '}
        <button className="primary" disabled={busy}>
          Find by phone
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {result && (
        <>
          {result.patients.length > 0 ? (
            <PatientTable patients={result.patients} onPick={onPick} />
          ) : (
            <p role="status" className="note">
              No patient found.
            </p>
          )}
          <p>
            Not in the list?{' '}
            <button onClick={() => onRegister(result.searched)}>Register a new patient</button>
          </p>
        </>
      )}
    </section>
  );
}
