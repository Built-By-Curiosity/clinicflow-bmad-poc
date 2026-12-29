import { execSync } from 'node:child_process';

/** Creates the fictional staff accounts; does nothing when they already exist. */
export default function globalSetup() {
  execSync('uv --directory ../api run python -m clinicflow_api.seed', { stdio: 'inherit' });
}
