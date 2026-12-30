import type { PatientListItem } from '@clinicflow/api-types';

interface Props {
  patients: PatientListItem[];
  disabled?: boolean;
  onPick: (patient: PatientListItem) => void;
}

export function PatientTable({ patients, disabled, onPick }: Props) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Patient</th>
            <th scope="col">Date of birth</th>
            <th scope="col">Phone</th>
            <th scope="col">Action</th>
          </tr>
        </thead>
        <tbody>
          {patients.map((p) => (
            <tr key={p.id}>
              <td>
                {p.first_name} {p.last_name}
              </td>
              <td>{p.date_of_birth}</td>
              <td>{p.phone}</td>
              <td>
                <button
                  type="button"
                  disabled={disabled}
                  onClick={() => onPick(p)}
                  aria-label={`Book ${p.first_name} ${p.last_name}, born ${p.date_of_birth}, ${p.phone}`}
                >
                  Book
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
