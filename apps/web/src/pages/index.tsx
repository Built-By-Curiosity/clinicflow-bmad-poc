import type { LoginResponse, Role } from '@clinicflow/api-types';
import type { ReactNode } from 'react';
import type { StaffApi } from '../api/client';
import { AppointmentsPage } from './AppointmentsPage';
import { AvailabilityPage } from './AvailabilityPage';
import { BookingPage } from './BookingPage';
import { MyDayPage } from './MyDayPage';
import { StaffPage } from './StaffPage';

interface Page {
  hash: string;
  label: string;
  /** Who sees the menu item and may open the page. The API enforces the same rule itself. */
  roles: readonly Role[];
  render: (api: StaffApi, me: LoginResponse['staff']) => ReactNode;
}

/**
 * The menu and the access check both read this list. A role's first page is its own day, where it
 * lands after login.
 */
export const PAGES: readonly Page[] = [
  {
    hash: '#/my-day',
    label: 'My day',
    roles: ['DOCTOR'],
    render: (api, me) => <MyDayPage api={api} myId={me.id} />,
  },
  {
    hash: '#/appointments',
    label: 'Appointments',
    roles: ['ADMIN', 'RECEPTIONIST'],
    render: (api, me) => <AppointmentsPage api={api} showCounts={me.role === 'ADMIN'} />,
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
