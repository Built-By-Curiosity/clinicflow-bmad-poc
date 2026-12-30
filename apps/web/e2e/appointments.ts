import type { Page } from '@playwright/test';

// Seeded patients, found by phone.
export const ODALYS = '(312) 555-0101';
export const BRAM = '(312) 555-0102';
export const IMOGEN = '(312) 555-0103';
export const RUFUS = '(312) 555-0104';
export const CASPIAN = '(312) 555-0108';
export const CLEMENTINE = '(312) 555-0115';
export const GIDEON = '(312) 555-0116';
export const LAZLO = '(312) 555-0118';
export const THADDEUS = '(312) 555-0120';

/** A Monday that earlier runs did not use, because appointments are never deleted. */
export function unusedMonday(): string {
  const day = new Date();
  const weeks = 10 + (Math.floor(Date.now() / 1000) % 5000);
  day.setUTCDate(day.getUTCDate() + ((8 - day.getUTCDay()) % 7) + 7 * weeks);
  return day.toISOString().slice(0, 10);
}

/** Opens the booking screen for a seeded patient, whatever step the page is at. */
export async function pickPatient(page: Page, phone: string) {
  const other = page.getByRole('button', { name: 'Choose another patient' });
  if (await other.isVisible()) await other.click();
  await findAndPick(page, phone);
}

/** From the search step. */
export async function findAndPick(page: Page, phone: string) {
  await page.getByLabel('Phone', { exact: true }).fill(phone);
  await page.getByRole('button', { name: 'Find by phone' }).click();
  await page.getByRole('button', { name: /^Book / }).click();
}

export async function fillSlot(page: Page, doctor: string, date: string, time: string) {
  await page.getByLabel('Doctor').selectOption(doctor);
  await page.getByLabel('Date', { exact: true }).fill(date);
  await page.getByLabel('Start').fill(time);
  await page.getByRole('button', { name: 'Book', exact: true }).click();
}

export async function book(page: Page, phone: string, doctor: string, date: string, time: string) {
  await pickPatient(page, phone);
  await fillSlot(page, doctor, date, time);
}
