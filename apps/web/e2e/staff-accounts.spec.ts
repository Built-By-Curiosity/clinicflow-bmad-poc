import { expect, test } from '@playwright/test';
import { ADMIN, logIn, menu } from './staff';

test('E01-REQ-09, 10, 11: the admin creates a receptionist, then disables them', async ({
  page,
}) => {
  // Accounts cannot be deleted, so every run uses a new fictional person.
  const unique = Date.now();
  const name = `Test Person ${unique}`;
  const email = `test.person.${unique}@maplegrove.example.com`;
  const password = 'synthetic-e2e-password';
  const row = page.getByRole('row', { name: email });
  const form = page.getByRole('form', { name: 'New account' });

  async function create() {
    await form.getByLabel('Name').fill(name);
    await form.getByLabel('Email').fill(email);
    await form.getByLabel('Role').selectOption('RECEPTIONIST');
    await form.getByLabel('Password').fill(password);
    await form.getByRole('button', { name: 'Create account' }).click();
  }

  await page.goto('/#/staff');
  await logIn(page, ADMIN);
  await expect(page.getByRole('row', { name: ADMIN })).toBeVisible();
  await expect(page.getByRole('row', { name: ADMIN }).getByRole('button')).toHaveCount(0);

  await create();
  await expect(row).toContainText('Active');
  await expect(form.getByLabel('Password')).toHaveValue('');
  await create();
  await expect(form.getByRole('alert')).toHaveText(
    'That email is already used by another account.',
  );
  await expect(row).toHaveCount(1);

  await page.getByRole('button', { name: 'Log out' }).click();
  await logIn(page, email, password);
  await expect(menu(page)).toHaveText(['Home', 'Appointments', 'Book appointment']);
  await page.getByRole('button', { name: 'Log out' }).click();

  await logIn(page, ADMIN);
  await page.getByRole('link', { name: 'Staff accounts' }).click();
  page.once('dialog', (dialog) => dialog.dismiss());
  await row.getByRole('button', { name: 'Disable' }).click();
  await expect(row).toContainText('Active');
  page.once('dialog', (dialog) => dialog.accept());
  await row.getByRole('button', { name: 'Disable' }).click();
  await expect(row).toContainText('Disabled');
  await expect(row.getByRole('button')).toHaveCount(0);

  await page.getByRole('button', { name: 'Log out' }).click();
  await logIn(page, email, password);
  await expect(page.getByRole('alert')).toHaveText('Wrong email or password.');
});
