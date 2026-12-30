import type { LoginResponse, Role } from '@clinicflow/api-types';
import type { ReactNode } from 'react';
import type { StaffApi } from '../api/client';
import { AppointmentsPage } from './AppointmentsPage';
import { AvailabilityPage } from './AvailabilityPage';
import { BookingPage } from './BookingPage';
import { StaffPage } from './StaffPage';

interface Page {
  hash: string;
  label: string;
  /** Who sees the menu item and may open the page. The API enforces the same rule itself. */
  roles: readonly Role[];
  render: (api: StaffApi, me: LoginResponse['staff']) => ReactNode;
}

export const HOME: Page = {
  hash: '#/',
  label: 'Home',
  roles: ['ADMIN', 'DOCTOR', 'RECEPTIONIST'],
  render: () => <h2>Home</h2>,
};

/** Each story adds its screens here; the menu and the access check both read this list. */
export const PAGES: readonly Page[] = [
  HOME,
  {
    hash: '#/appointments',
    label: 'Appointments',
    roles: ['ADMIN', 'RECEPTIONIST'],
    render: (api) => <AppointmentsPage api={api} />,
  },
  {
    hash: '#/book',
    label: 'Book appointment',
    roles: ['ADMIN', 'RECEPTIONIST'],
    render: (api) => <BookingPage api={api} />,
  },
  {
    hash: '#/availability',
    label: 'Availability',
    roles: ['ADMIN', 'DOCTOR'],
    render: (api, me) => <AvailabilityPage api={api} me={me} />,
  },
  {
    hash: '#/staff',
    label: 'Staff accounts',
    roles: ['ADMIN'],
    render: (api, me) => <StaffPage api={api} myId={me.id} />,
  },
];
