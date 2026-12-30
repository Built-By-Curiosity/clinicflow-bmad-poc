import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { ADMIN, logIn } from './staff';

export async function switchTo(page: Page, email: string, password?: string) {
  await page.getByRole('button', { name: 'Log out' }).click();
  await logIn(page, email, password);
}

/** Logs in as the ADMIN and creates a doctor, because parallel tests book the seeded ones. */
export async function createDoctor(page: Page, label: string) {
  const unique = Date.now();
  const doctor = {
    name: `Dr. Test ${label} ${unique}`,
    email: `test.${label.toLowerCase()}.${unique}@maplegrove.example.com`,
    password: 'synthetic-e2e-password',
  };
  await page.goto('/#/staff');
  await logIn(page, ADMIN);
  const account = page.getByRole('form', { name: 'New account' });
  await account.getByLabel('Name').fill(doctor.name);
  await account.getByLabel('Email').fill(doctor.email);
  await account.getByLabel('Role').selectOption('DOCTOR');
  await account.getByLabel('Password').fill(doctor.password);
  await account.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByRole('row', { name: doctor.email })).toContainText('Active');
  return doctor;
}

/** As the ADMIN: accounts cannot be deleted, but this takes the doctor off the lists. */
export async function disableDoctor(page: Page, email: string) {
  await page.getByRole('link', { name: 'Staff accounts' }).click();
  page.once('dialog', (dialog) => dialog.accept());
  const row = page.getByRole('row', { name: email });
  await row.getByRole('button', { name: 'Disable' }).click();
  await expect(row).toContainText('Disabled');
}
