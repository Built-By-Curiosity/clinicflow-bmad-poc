import { expect, test } from '@playwright/test';
import { THADDEUS, book, unusedMonday } from './appointments';
import { createDoctor, disableDoctor, switchTo } from './doctors';
import { ADMIN, RECEPTIONIST, menu } from './staff';

test('E03-REQ-01, 04, 06: a doctor sets hours, and booking outside them is refused', async ({
  page,
}) => {
  const { name, email, password } = await createDoctor(page, 'Hours');

  await switchTo(page, email, password);
  await expect(menu(page)).toHaveText(['My day', 'Availability']);
  await page.getByRole('link', { name: 'Availability' }).click();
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
  await page.getByRole('link', { name: 'Availability' }).click();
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

  await disableDoctor(page, email);
});
