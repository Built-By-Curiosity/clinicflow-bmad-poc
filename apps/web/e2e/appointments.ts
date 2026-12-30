import type { Page } from '@playwright/test';

/** A Monday that earlier runs did not use, because appointments are never deleted. */
export function unusedMonday(): string {
  const day = new Date();
  const weeks = 10 + (Math.floor(Date.now() / 1000) % 5000);
  day.setUTCDate(day.getUTCDate() + ((8 - day.getUTCDay()) % 7) + 7 * weeks);
  return day.toISOString().slice(0, 10);
}

export async function book(
  page: Page,
  patient: string,
  doctor: string,
  date: string,
  time: string,
) {
  const option = page.getByLabel(/^Patient/).getByRole('option', { name: patient });
  await page.getByLabel(/^Patient/).selectOption(await option.getAttribute('value'));
  await page.getByLabel('Doctor').selectOption(doctor);
  await page.getByLabel('Date').fill(date);
  await page.getByLabel('Start').fill(time);
  await page.getByRole('button', { name: 'Book', exact: true }).click();
}
