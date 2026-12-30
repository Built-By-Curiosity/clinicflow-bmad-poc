import { expect, test } from '@playwright/test';
import { ADMIN, DOCTOR, RECEPTIONIST, logIn, menu } from './staff';

for (const [role, email, items] of [
  ['ADMIN', ADMIN, ['Home', 'Appointments', 'Book appointment', 'Availability', 'Staff accounts']],
  ['DOCTOR', DOCTOR, ['Home', 'Availability']],
  ['RECEPTIONIST', RECEPTIONIST, ['Home', 'Appointments', 'Book appointment']],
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
  await expect(page.getByRole('cell', { name: RECEPTIONIST, exact: true })).toBeVisible();
});

test('E01-REQ-06: a 401 during the session returns to the login screen', async ({ page }) => {
  await page.goto('/');
  await logIn(page, ADMIN);
  await expect(menu(page)).toHaveCount(5);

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
