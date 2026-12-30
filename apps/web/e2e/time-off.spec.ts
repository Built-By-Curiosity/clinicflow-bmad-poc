import { expect, test } from '@playwright/test';
import { CLEMENTINE, GIDEON, book, unusedMonday } from './appointments';
import { createDoctor, disableDoctor, switchTo } from './doctors';
import { ADMIN, RECEPTIONIST } from './staff';

// The screens must use clinic time (Chicago) even when the browser is elsewhere.
test.use({ timezoneId: 'Asia/Kolkata' });

test('E03-REQ-08, 09, 11: time off lists the affected appointment until it is moved', async ({
  page,
}) => {
  const monday = unusedMonday();
  const affected = page.getByRole('region', { name: 'Booked outside availability' });
  const doctor = await createDoctor(page, 'Away');

  async function openAvailability() {
    await page.getByRole('link', { name: 'Availability' }).click();
    await page.getByLabel('Doctor').selectOption(doctor.name);
  }

  await openAvailability();
  await expect(affected).toContainText('None.');
  await page.getByRole('button', { name: 'Add hours' }).click();
  await page.getByLabel('Start, row 1').fill('08:00');
  await page.getByLabel('End, row 1').fill('17:00');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Weekly hours saved.');

  await switchTo(page, RECEPTIONIST);
  await page.getByRole('link', { name: 'Book appointment' }).click();
  await book(page, CLEMENTINE, doctor.name, monday, '09:00');
  await expect(page.getByRole('status')).toContainText('Booked: Clementine Zhao');

  await switchTo(page, ADMIN);
  await openAvailability();
  await page.getByLabel('From').fill(`${monday}T17:00`);
  await page.getByLabel('Until').fill(`${monday}T08:00`);
  await page.getByRole('button', { name: 'Add time off' }).click();
  await expect(page.getByRole('alert')).toHaveText('Not added: the end must be after the start.');
  await page.getByLabel('From').fill(`${monday}T08:00`);
  await page.getByLabel('Until').fill(`${monday}T17:00`);
  await page.getByRole('button', { name: 'Add time off' }).click();
  await expect(page.getByRole('status')).toHaveText('Time off added.');
  await expect(page.getByRole('listitem').filter({ hasText: 'Monday' })).toContainText(
    /8:00\sAM to .*5:00\sPM/,
  );
  await expect(affected.getByRole('row', { name: 'Clementine Zhao' })).toContainText(/9:00\sAM/);

  await switchTo(page, RECEPTIONIST);
  await page.getByRole('link', { name: 'Book appointment' }).click();
  await book(page, GIDEON, doctor.name, monday, '10:00');
  await expect(page.getByRole('alert')).toHaveText('Not booked: outside availability.');

  await page.getByRole('link', { name: 'Appointments' }).click();
  const mine = affected.getByRole('row', { name: doctor.name });
  await mine.getByRole('button', { name: 'Show the day of Clementine Zhao' }).click();
  await expect(page.getByLabel('Day', { exact: true })).toHaveValue(monday);
  await page.getByRole('button', { name: 'Reschedule Clementine Zhao, 09:00' }).click();
  const move = page.getByRole('form', { name: 'Reschedule Clementine Zhao' });
  const nextWeek = new Date(`${monday}T12:00:00Z`);
  nextWeek.setUTCDate(nextWeek.getUTCDate() + 7);
  await move.getByLabel('Date').fill(nextWeek.toISOString().slice(0, 10));
  await move.getByRole('button', { name: 'Save new time' }).click();
  await expect(page.getByRole('status')).toContainText('Rescheduled: Clementine Zhao');
  await expect(mine).toHaveCount(0);

  await switchTo(page, ADMIN);
  await openAvailability();
  await expect(affected).toContainText('None.');
  await page.getByLabel('From').fill(`${monday}T09:00`); // the correction, typed before removing
  await page.getByRole('button', { name: 'Remove time off' }).click();
  await expect(page.getByRole('status')).toHaveText('Time off removed.');
  await expect(page.getByLabel('From')).toHaveValue(`${monday}T09:00`);
  await expect(page.getByText('No time off planned.')).toBeVisible();
  await disableDoctor(page, doctor.email);
});
