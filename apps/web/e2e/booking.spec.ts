import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import { RECEPTIONIST, logIn } from './staff';

// The screen must use clinic time (Chicago) even when the browser is elsewhere.
test.use({ timezoneId: 'Asia/Kolkata' });

/** A Monday that earlier runs did not use, because bookings cannot be removed yet. */
function unusedMonday(): string {
  const day = new Date();
  const weeks = 10 + (Math.floor(Date.now() / 1000) % 5000);
  day.setUTCDate(day.getUTCDate() + ((8 - day.getUTCDay()) % 7) + 7 * weeks);
  return day.toISOString().slice(0, 10);
}

async function book(page: Page, patient: string, doctor: string, date: string, time: string) {
  const option = page.getByLabel(/^Patient/).getByRole('option', { name: patient });
  await page.getByLabel(/^Patient/).selectOption(await option.getAttribute('value'));
  await page.getByLabel('Doctor').selectOption(doctor);
  await page.getByLabel('Date').fill(date);
  await page.getByLabel('Start').fill(time);
  await page.getByRole('button', { name: 'Book', exact: true }).click();
}

test('E04-REQ-11: a receptionist books, then sees why a clash is refused', async ({ page }) => {
  const monday = unusedMonday();
  await page.goto('/');
  await logIn(page, RECEPTIONIST);
  await page.getByRole('link', { name: 'Book appointment' }).click();

  await book(page, 'Fenwick, Odalys', 'Dr. Aisha Rahman', monday, '09:00');
  const booked = page.getByRole('status');
  await expect(booked).toContainText('Booked: Odalys Fenwick with Dr. Aisha Rahman, Monday');
  await expect(booked).toContainText(/9:00\sAM, 15 minutes/);

  await book(page, 'Castellan, Bram', 'Dr. Aisha Rahman', monday, '09:00');
  await expect(page.getByRole('alert')).toHaveText('Not booked: doctor busy.');
  await expect(booked).toHaveCount(0);

  await book(page, 'Fenwick, Odalys', 'Dr. Tom Becker', monday, '09:00');
  await expect(page.getByRole('alert')).toHaveText('Not booked: patient busy.');

  await book(page, 'Castellan, Bram', 'Dr. Aisha Rahman', monday, '17:00');
  await expect(page.getByRole('alert')).toHaveText('Not booked: outside hours.');

  await book(page, 'Castellan, Bram', 'Dr. Aisha Rahman', '2020-01-06', '09:00');
  await expect(page.getByRole('alert')).toHaveText('Not booked: in the past.');

  // No answer from the API is not a refusal: the booking may have been saved.
  await page.route('**/appointments', (route) => route.abort());
  await book(page, 'Castellan, Bram', 'Dr. Aisha Rahman', monday, '10:00');
  await expect(page.getByRole('alert')).toContainText('it may have been saved');
});
