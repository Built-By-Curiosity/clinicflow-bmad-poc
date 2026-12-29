// Hand-written convenience aliases over the generated OpenAPI types.
export type { paths, components } from './schema';
import type { components } from './schema';

export type Schemas = components['schemas'];
export type CreateStaffRequest = Schemas['CreateStaffRequest'];
export type HealthResponse = Schemas['HealthResponse'];
export type LoginRequest = Schemas['LoginRequest'];
export type LoginResponse = Schemas['LoginResponse'];
export type Role = Schemas['Role'];
export type StaffListItem = Schemas['StaffListItem'];
