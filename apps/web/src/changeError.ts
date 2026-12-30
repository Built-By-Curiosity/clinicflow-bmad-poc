import { ApiError } from './api/client';

/** What to tell the user when a change fails. The hint is for input the API could not accept. */
export function explainChangeError(
  error: unknown,
  action: string,
  hint: string,
  whatNext = 'Check that day on the Appointments page before you try it again.',
): string {
  // RangeError: the date could not be read, so nothing was sent.
  const refused = error instanceof ApiError && error.status < 500;
  if (refused || error instanceof RangeError) {
    const reason = error instanceof ApiError ? error.reason : null;
    return `Not ${action}: ${reason ?? hint}.`;
  }
  return 'The change could not be confirmed, and it may have been saved. ' + whatNext;
}
