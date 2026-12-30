// Hand-written convenience aliases over the generated OpenAPI types.
export type { paths, components } from './schema';
import type { components } from './schema';

export type Schemas = components['schemas'];
export type AppointmentListItem = Schemas['AppointmentListItem'];
export type AppointmentResponse = Schemas['AppointmentResponse'];
export type BookAppointmentRequest = Schemas['BookAppointmentRequest'];
export type CreateStaffRequest = Schemas['CreateStaffRequest'];
export type DoctorListItem = Schemas['DoctorListItem'];
export type HealthResponse = Schemas['HealthResponse'];
export type LoginRequest = Schemas['LoginRequest'];
export type LoginResponse = Schemas['LoginResponse'];
export type PatientListItem = Schemas['PatientListItem'];
export type RescheduleRequest = Schemas['RescheduleRequest'];
export type Role = Schemas['Role'];
export type StaffListItem = Schemas['StaffListItem'];
