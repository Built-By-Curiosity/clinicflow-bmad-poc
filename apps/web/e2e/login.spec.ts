import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';

// Fictional accounts from apps/api/src/clinicflow_api/seed.py
const ADMIN = 'morgan.ellis@maplegrove.example.com';
const DOCTOR = 'aisha.rahman@maplegrove.example.com';
const RECEPTIONIST = 'priya.nolan@maplegrove.example.com';

async function logIn(page: Page, email: string, password = process.env.SEED_STAFF_PASSWORD) {
  if (!password) throw new Error('Set SEED_STAFF_PASSWORD in .env');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Log in' }).click();
}

const menu = (page: Page) => page.getByRole('navigation', { name: 'Main' }).getByRole('link');

for (const [role, email, items] of [
  ['ADMIN', ADMIN, ['Home', 'Staff accounts']],
  ['DOCTOR', DOCTOR, ['Home']],
  ['RECEPTIONIST', RECEPTIONIST, ['Home']],
] as const) {
  test(`E01-REQ-05: ${role} sees only their menu items`, async ({ page }) => {
    await page.goto('/');
    await logIn(page, email);
    await expect(page.getByText(`(${role})`)).toBeVisible();
    await expect(menu(page)).toHaveText([...items]);
  });
}

test('E01-REQ-03: wrong password stays on the login screen', async ({ page }) => {
  await page.goto('/');
  await logIn(page, RECEPTIONIST, 'wrong');
  await expect(page.getByRole('alert')).toHaveText('Wrong email or password.');
  await expect(page.getByRole('button', { name: 'Log in' })).toBeEnabled();
});

test('INV-5: receptionist is refused the admin page, then the admin reaches it', async ({
  page,
}) => {
  await page.goto('/#/staff');
  await logIn(page, RECEPTIONIST);
  await expect(page.getByRole('alert')).toHaveText('Your role does not allow this page.');
  await expect(page.getByRole('table')).toHaveCount(0);

  await page.getByRole('button', { name: 'Log out' }).click();
  await logIn(page, ADMIN);
  await page.getByRole('link', { name: 'Staff accounts' }).click();
  await expect(page.getByRole('cell', { name: RECEPTIONIST })).toBeVisible();
});

test('E01-REQ-06: a 401 during the session returns to the login screen', async ({ page }) => {
  await page.goto('/');
  await logIn(page, ADMIN);
  await expect(menu(page)).toHaveCount(2);

  // Spoil the token on its way out, so the real API answers 401.
  await page.route('**/staff', (route) =>
    route.continue({
      headers: { ...route.request().headers(), authorization: 'Bearer no-longer-valid' },
    }),
  );
  await page.getByRole('link', { name: 'Staff accounts' }).click();
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible();
  await expect(page.getByRole('alert')).toHaveText('Your session expired. Log in again.');
  await expect(menu(page)).toHaveCount(0);
});
