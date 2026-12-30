import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import { THADDEUS, book, unusedMonday } from './appointments';
import { ADMIN, RECEPTIONIST, logIn, menu } from './staff';

async function switchTo(page: Page, email: string, password?: string) {
  await page.getByRole('button', { name: 'Log out' }).click();
  await logIn(page, email, password);
}

test('E03-REQ-01, 04, 06: a doctor sets hours, and booking outside them is refused', async ({
  page,
}) => {
  // Its own doctor: tests that run at the same time book the seeded ones.
  const unique = Date.now();
  const name = `Dr. Test Hours ${unique}`;
  const email = `test.hours.${unique}@maplegrove.example.com`;
  const password = 'synthetic-e2e-password';
  await page.goto('/#/staff');
  await logIn(page, ADMIN);
  const account = page.getByRole('form', { name: 'New account' });
  await account.getByLabel('Name').fill(name);
  await account.getByLabel('Email').fill(email);
  await account.getByLabel('Role').selectOption('DOCTOR');
  await account.getByLabel('Password').fill(password);
  await account.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByRole('row', { name: email })).toContainText('Active');

  await switchTo(page, email, password);
  await expect(menu(page)).toHaveText(['Home', 'Weekly hours']);
  await page.getByRole('link', { name: 'Weekly hours' }).click();
  await expect(page.getByText('No hours: appointments cannot be booked.')).toBeVisible();
  await page.getByRole('button', { name: 'Add hours' }).click();
  await page.getByLabel('Start, row 1').fill('12:00');
  await page.getByLabel('End, row 1').fill('08:00');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('alert')).toContainText(
    'Not saved: each end must be after its start',
  );
  await expect(page.getByLabel('Start, row 1')).toHaveValue('12:00');
  await page.getByLabel('Start, row 1').fill('08:00');
  await page.getByLabel('End, row 1').fill('12:00');
  await expect(page.getByRole('alert')).toHaveCount(0); // it was about the old times
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Weekly hours saved.');
  await expect(page.getByRole('alert')).toHaveCount(0);

  await switchTo(page, RECEPTIONIST);
  await page.getByRole('link', { name: 'Book appointment' }).click();
  const monday = unusedMonday();
  await book(page, THADDEUS, name, monday, '13:00');
  await expect(page.getByRole('alert')).toHaveText('Not booked: outside hours.');
  await book(page, THADDEUS, name, monday, '10:00');
  await expect(page.getByRole('status')).toContainText(`Booked: Thaddeus Iyer with ${name}`);

  // The ADMIN sees the stored week and covers for the doctor (E03-REQ-03).
  await switchTo(page, ADMIN);
  await page.getByRole('link', { name: 'Weekly hours' }).click();
  await page.getByLabel('Doctor').selectOption(name);
  await expect(page.getByLabel('Day, row 1')).toHaveValue('0');
  await expect(page.getByLabel('Start, row 1')).toHaveValue('08:00');
  await expect(page.getByLabel('End, row 1')).toHaveValue('12:00');
  await page.getByRole('button', { name: 'Add hours' }).click();
  await page.getByLabel('Start, row 2').fill('13:00');
  await page.getByLabel('End, row 2').fill('17:00');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Weekly hours saved.');
  await page.getByRole('button', { name: 'Remove, row 1' }).click();
  await expect(page.getByRole('status')).toHaveCount(0); // no longer what is stored
  await expect(page.getByLabel('Start, row 1')).toHaveValue('13:00');

  await page.getByRole('link', { name: 'Staff accounts' }).click();
  page.once('dialog', (dialog) => dialog.accept());
  const row = page.getByRole('row', { name: email });
  await row.getByRole('button', { name: 'Disable' }).click();
  await expect(row).toContainText('Disabled');
});
