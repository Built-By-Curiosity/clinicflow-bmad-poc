import { expect, test } from '@playwright/test';
import { LAZLO, fillSlot, unusedMonday } from './appointments';
import { DOCTOR, RECEPTIONIST, logIn } from './staff';

const DOCTOR_NAME = 'Dr. Tom Becker';

test('E02-REQ-02, 08: a receptionist finds a patient by phone and books them', async ({ page }) => {
  await page.goto('/#/book');
  await logIn(page, RECEPTIONIST);
  await page.getByLabel('Phone', { exact: true }).fill('555');
  await page.getByRole('button', { name: 'Find by phone' }).click();
  await expect(page.getByRole('alert')).toHaveText('Not searched: check the phone number.');

  await page.getByLabel('Phone', { exact: true }).fill(LAZLO);
  await page.getByRole('button', { name: 'Find by phone' }).click();
  await page.getByRole('button', { name: 'Book Lazlo Pemberton' }).click();
  await expect(page.getByText('Lazlo Pemberton, born 1980-05-27')).toBeVisible();
  await expect(page.getByLabel('Length')).toHaveValue('15');
  await fillSlot(page, DOCTOR_NAME, unusedMonday(), '13:00');
  await expect(page.getByRole('status')).toContainText('Booked: Lazlo Pemberton');
});

test('E02-REQ-01, 03, 06, 07: register with intake, then see the duplicate warning', async ({
  page,
}) => {
  // Patients are never deleted, so every run registers someone else.
  const lastName = `Testperson${Date.now()}`;
  const fill = (label: string | RegExp, value: string) => page.getByLabel(label).fill(value);
  const find = async () => {
    await fill('Last name', lastName);
    await fill('Date of birth', '1990-02-03');
    await page.getByRole('button', { name: 'Find by name' }).click();
  };
  const fillTheRest = async () => {
    await expect(page.getByLabel('Last name')).toHaveValue(lastName);
    await expect(page.getByLabel('Date of birth')).toHaveValue('1990-02-03');
    await fill('First name', 'Synthia');
    await fill(/^Phone/, '312 555 0150');
    await fill('Reason for visit', 'Sore throat');
    await fill(/^Allergies/, 'none known');
    await fill('Emergency contact name', 'Mock Testperson');
    await fill('Emergency contact phone', '312 555 0151');
  };
  const register = page.getByRole('button', { name: 'Register', exact: true });
  const toRegistration = page.getByRole('button', { name: 'Register a new patient' });

  await page.goto('/#/book');
  await logIn(page, RECEPTIONIST);
  await expect(toRegistration).toHaveCount(0); // search first (D-10)
  await find();
  await expect(page.getByRole('status')).toHaveText('No patient found.');
  await toRegistration.click();
  await fillTheRest();

  await fill('Emergency contact phone', '12');
  await register.click();
  await expect(page.getByRole('alert')).toContainText('Not registered: check the phone numbers');
  await expect(page.getByLabel('Reason for visit')).toHaveValue('Sore throat');
  await fill('Emergency contact phone', '312 555 0151');

  await page.route('**/patients', (route) => route.abort());
  await register.click();
  await expect(page.getByRole('alert')).toContainText('it may have been saved. Press Register');
  await expect(page.getByLabel('Reason for visit')).toHaveValue('Sore throat');
  await page.unroute('**/patients');
  await register.click();
  await expect(page.getByText(`Synthia ${lastName}, born 1990-02-03`)).toBeVisible();
  await expect(page.getByLabel('Length')).toHaveValue('30');
  await fillSlot(page, DOCTOR_NAME, unusedMonday(), '14:00');
  await expect(page.getByRole('status')).toContainText(`Booked: Synthia ${lastName}`);

  await page.getByRole('button', { name: 'Choose another patient' }).click();
  await find();
  await expect(page.getByRole('row', { name: lastName })).toHaveCount(1);
  await toRegistration.click();
  await fillTheRest();
  await register.click();
  const warning = page.getByRole('alert');
  await expect(warning).toContainText('is already registered');
  await expect(warning.getByRole('row', { name: lastName })).toHaveCount(1);

  // An edit withdraws the warning, because it was about the earlier answers.
  await fill('Reason for visit', 'Sore throat again');
  await expect(warning).toHaveCount(0);
  await register.click();
  await warning.getByRole('button', { name: 'Register anyway' }).click();
  await expect(page.getByText('Registered:')).toBeVisible();

  await page.getByRole('button', { name: 'Choose another patient' }).click();
  await find();
  await expect(page.getByRole('row', { name: lastName })).toHaveCount(2);
});

test('INV-5: a doctor cannot open the search', async ({ page }) => {
  await page.goto('/#/book');
  await logIn(page, DOCTOR);
  await expect(page.getByRole('alert')).toHaveText('Your role does not allow this page.');
  await expect(page.getByLabel('Phone', { exact: true })).toHaveCount(0);
});
