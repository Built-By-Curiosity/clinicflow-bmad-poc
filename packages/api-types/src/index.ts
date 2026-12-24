// Hand-written convenience aliases over the generated OpenAPI types.
export type { paths, components } from './schema';
import type { components } from './schema';

export type Schemas = components['schemas'];
export type HealthResponse = Schemas['HealthResponse'];
