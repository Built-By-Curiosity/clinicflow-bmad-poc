import type { StaffApi } from '../api/client';
import { BookingFlow } from '../components/BookingFlow';

export function BookingPage({ api }: { api: StaffApi }) {
  return (
    <>
      <h2>Book appointment</h2>
      <BookingFlow api={api} />
    </>
  );
}
