import { expect, test } from '@playwright/test';
import { IMOGEN, RUFUS, book, unusedMonday } from './appointments';
import { RECEPTIONIST, logIn } from './staff';

// The screen must use clinic time (Chicago) even when the browser is elsewhere.
test.use({ timezoneId: 'Asia/Kolkata' });

test('E04-REQ-20: a receptionist reschedules, then cancels with a reason', async ({ page }) => {
  // Other people than in booking.spec.ts, which may pick the same Monday.
  const doctor = 'Dr. Lucia Moreno';
  const monday = unusedMonday();
  await page.goto('/');
  await logIn(page, RECEPTIONIST);
  await page.getByRole('link', { name: 'Book appointment' }).click();
  for (const [patient, time] of [
    [IMOGEN, '09:00'],
    [RUFUS, '10:00'],
  ] as const) {
    await book(page, patient, doctor, monday, time);
    await expect(page.getByRole('status')).toContainText('Booked:');
  }

  await page.getByRole('link', { name: 'Appointments' }).click();
  await page.getByLabel('Day', { exact: true }).fill(monday);
  const row = page.getByRole('row', { name: 'Imogen Thackeray' });
  await expect(row).toContainText('09:00');

  // Longer, and 15 minutes later: overlaps its own old slot after the first save.
  await row.getByRole('button', { name: 'Reschedule' }).click();
  const move = page.getByRole('form', { name: 'Reschedule Imogen Thackeray' });
  await expect(move.getByLabel('Date')).toHaveValue(monday);
  await expect(move.getByLabel('Start')).toHaveValue('09:00');
  await move.getByLabel('Length').selectOption('30');
  await move.getByRole('button', { name: 'Save new time' }).click();
  await expect(row).toContainText('30 min');
  await row.getByRole('button', { name: 'Reschedule' }).click();
  await move.getByLabel('Start').fill('09:15');
  await move.getByRole('button', { name: 'Save new time' }).click();
  await expect(page.getByRole('status')).toContainText(/Rescheduled: Imogen .*9:15\sAM, 30 min/);
  await expect(row).toContainText('09:15');

  await row.getByRole('button', { name: 'Reschedule' }).click();
  await move.getByLabel('Start').fill('10:00');
  await move.getByRole('button', { name: 'Save new time' }).click();
  await expect(page.getByRole('alert')).toHaveText('Not rescheduled: doctor busy.');
  await expect(row).toContainText('09:15');

  await row.getByRole('button', { name: 'Cancel' }).click();
  const cancel = page.getByRole('form', { name: 'Cancel Imogen Thackeray' });
  const submit = cancel.getByRole('button', { name: 'Cancel appointment' });
  await cancel.getByLabel('Reason').fill('   ');
  await submit.click();
  await expect(page.getByRole('alert')).toHaveText('Not cancelled: give a reason.');
  await expect(row).toContainText('Booked');
  await cancel.getByLabel('Reason').fill('caller is away');
  await submit.click();
  await expect(page.getByRole('status')).toContainText('Cancelled: Imogen Thackeray');
  await expect(page.getByRole('status')).not.toContainText('late');
  await expect(row).toContainText('Cancelled: caller is away');
  await expect(row.getByRole('button')).toHaveCount(0);
});

test('E04-REQ-18, 20: a late cancellation is marked late', async ({ page }) => {
  // A real one needs an open slot within 24 hours, so the API's answers are stand-ins here;
  // the 24-hour rule itself is covered by the API tests.
  const visit = {
    id: 1,
    patient_id: 1,
    doctor_id: 1,
    starts_at: '2030-01-07T15:00:00Z',
    length_minutes: 15,
    status: 'booked',
    cancel_reason: null as string | null,
    cancelled_late: false,
  };
  await page.route(/\/appointments\?date=/, (route) =>
    route.fulfill({
      headers: { 'access-control-allow-origin': '*' },
      json: [{ ...visit, patient_name: 'Rufus Okonjo', doctor_name: 'Dr. Tom Becker' }],
    }),
  );
  await page.route('**/appointments/1/cancel', (route) => {
    Object.assign(visit, { status: 'cancelled', cancel_reason: 'ill', cancelled_late: true });
    return route.fulfill({ headers: { 'access-control-allow-origin': '*' }, json: visit });
  });

  await page.goto('/#/appointments');
  await logIn(page, RECEPTIONIST);
  await page.getByRole('button', { name: 'Cancel Rufus Okonjo, 09:00' }).click();
  await page.getByLabel('Reason').fill('ill');
  await page.getByRole('button', { name: 'Cancel appointment' }).click();
  await expect(page.getByRole('status')).toContainText('This was a late cancellation.');
  await expect(page.getByRole('row', { name: 'Rufus Okonjo' })).toContainText(
    'Cancelled late: ill',
  );
});

test('a change made elsewhere shows up in the open form and after a refusal', async ({ page }) => {
  const visit = {
    id: 1,
    patient_id: 1,
    doctor_id: 1,
    starts_at: '2030-01-07T15:00:00Z',
    length_minutes: 15,
    status: 'booked',
    cancel_reason: null as string | null,
    cancelled_late: false,
    patient_name: 'Rufus Okonjo',
    doctor_name: 'Dr. Tom Becker',
  };
  const headers = { 'access-control-allow-origin': '*' };
  await page.route(/\/appointments\?date=/, (route) => route.fulfill({ headers, json: [visit] }));
  await page.route('**/appointments/1/reschedule', (route) =>
    route.fulfill({ status: 409, headers, json: { detail: 'already cancelled' } }),
  );
  await page.goto('/#/appointments');
  await logIn(page, RECEPTIONIST);
  const row = page.getByRole('row', { name: 'Rufus Okonjo' });
  await expect(row).toContainText('09:00');

  visit.starts_at = '2030-01-07T17:00:00Z';
  await row.getByRole('button', { name: 'Reschedule' }).click();
  await expect(page.getByLabel('Start')).toHaveValue('11:00');

  visit.status = 'cancelled';
  visit.cancel_reason = 'ill';
  await page.getByLabel('Doctor').selectOption('Dr. Tom Becker');
  await page.getByRole('button', { name: 'Save new time' }).click();
  await expect(page.getByRole('alert')).toHaveText('Not rescheduled: already cancelled.');
  await expect(row).toContainText('Cancelled: ill');
});
