/** The clinic's time zone: the API's own setting and default, so the two cannot differ. */
const CLINIC_TZ: string = import.meta.env.CLINIC_TZ ?? 'America/Chicago';

// Swedish dates are written like ISO ones: 2026-01-05 09:00:00.
const wallClock = new Intl.DateTimeFormat('sv-SE', {
  timeZone: CLINIC_TZ,
  dateStyle: 'short',
  timeStyle: 'medium',
});
const display = new Intl.DateTimeFormat('en-US', {
  timeZone: CLINIC_TZ,
  dateStyle: 'full',
  timeStyle: 'short',
});

/** How far the clinic's clock is ahead of UTC at an instant, in ms (negative in Chicago). */
function clinicOffset(instant: number): number {
  return Date.parse(`${wallClock.format(instant).replace(' ', 'T')}Z`) - instant;
}

/** The instant of a date and time on the clinic's clock, whatever the browser's time zone. */
export function fromClinicTime(date: string, time: string): string {
  const asIfUtc = Date.parse(`${date}T${time}Z`);
  // The first guess can fall on the other side of a clock change; the second settles it.
  const guess = asIfUtc - clinicOffset(asIfUtc);
  return new Date(asIfUtc - clinicOffset(guess)).toISOString();
}

/** The clinic's date (2026-01-05) and time (09:00) at an instant. */
export function toClinicTime(instant: string | number): { date: string; time: string } {
  const [date = '', time = ''] = wallClock.format(new Date(instant)).split(' ');
  return { date, time: time.slice(0, 5) };
}

export function formatClinicTime(instant: string): string {
  return display.format(new Date(instant));
}
