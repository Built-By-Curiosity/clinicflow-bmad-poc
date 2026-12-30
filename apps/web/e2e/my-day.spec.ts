import { expect, test } from '@playwright/test';
import { CASPIAN, findAndPick, unusedMonday } from './appointments';
import { createDoctor, disableDoctor, switchTo } from './doctors';
import { ADMIN, RECEPTIONIST, logIn } from './staff';

// The screens must use clinic time (Chicago) even when the browser is elsewhere.
test.use({ timezoneId: 'Asia/Kolkata' });

function nextDay(date: string): string {
  return new Date(Date.parse(date) + 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

test('E05-REQ-01..08: each role opens on its own day', async ({ page }) => {
  // A Tuesday, because the other tests cancel on Mondays and that would change the counts.
  const today = nextDay(unusedMonday());
  const doctor = await createDoctor(page, 'Today');
  await page.getByRole('link', { name: 'Availability' }).click();
  await page.getByLabel('Doctor').selectOption(doctor.name);
  await page.getByRole('button', { name: 'Add hours' }).click();
  await page.getByLabel('Day, row 1').selectOption('Tuesday');
  await page.getByLabel('Start, row 1').fill('08:00');
  await page.getByLabel('End, row 1').fill('17:00');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Weekly hours saved.');

  // From here on "today" is that Tuesday, late in the evening, when it is already Wednesday in UTC
  // and in the browser's own time zone: for the browser through its clock, and for the API, whose
  // clock cannot be moved, by adding the date to the doctor's request.
  await page.clock.setFixedTime(new Date(`${nextDay(today)}T04:00:00Z`));
  await page.route(/\/dashboard\/doctors\/\d+$/, (route) =>
    route.continue({ url: `${route.request().url()}?date=${today}` }),
  );

  await switchTo(page, RECEPTIONIST);
  await expect(page.getByRole('heading', { name: 'Appointments' })).toBeVisible();
  await expect(page.getByLabel('Day', { exact: true })).toHaveValue(today);
  await expect(page.getByText('Late cancellations')).toHaveCount(0);
  const slot = page.getByRole('button', { name: `Book 09:30 with ${doctor.name}` });
  await slot.click();
  await findAndPick(page, CASPIAN);
  await expect(page.getByLabel('Date', { exact: true })).toHaveValue(today);
  await expect(page.getByLabel('Start')).toHaveValue('09:30');
  await page.getByRole('button', { name: 'Book', exact: true }).click();
  await expect(page.getByRole('status')).toContainText(
    `Booked: Caspian Whitlock with ${doctor.name}`,
  );
  await page.getByRole('button', { name: 'Back to the day' }).click();
  const row = page.getByRole('row', { name: doctor.name });
  await expect(row).toContainText('Caspian Whitlock');
  await expect(slot).toHaveCount(0);
  for (const other of ['Dr. Aisha Rahman', 'Dr. Tom Becker']) {
    const time = other === 'Dr. Tom Becker' ? '11:00' : '10:00';
    await page.getByRole('button', { name: `Book ${time} with ${other}` }).click();
    await findAndPick(page, CASPIAN);
    await page.getByRole('button', { name: 'Book', exact: true }).click();
    await expect(page.getByRole('status')).toContainText(`Booked: Caspian Whitlock with ${other}`);
    await page.getByRole('button', { name: 'Back to the day' }).click();
  }
  for (const name of [doctor.name, 'Dr. Aisha Rahman', 'Dr. Tom Becker']) {
    await expect(page.getByRole('row', { name })).toContainText('Caspian Whitlock');
  }

  await switchTo(page, doctor.email, doctor.password);
  await expect(page.getByRole('heading', { name: 'My day' })).toBeVisible();
  await expect(page.getByRole('row')).toHaveCount(2); // the header and one appointment
  await expect(page.getByRole('row', { name: 'Caspian Whitlock' })).toContainText(
    /09:30.*Standard, 15 min.*Earache since weekend/,
  );

  await switchTo(page, ADMIN);
  await expect(page.getByLabel('Day', { exact: true })).toHaveValue(today);
  const counts = page.getByRole('region', { name: 'Daily counts' });
  await expect(counts).toContainText('Cancellations: 0');
  await expect(counts).toContainText('Reminders queued: 3');
  await row.getByRole('button', { name: 'Cancel' }).click();
  await page.getByLabel('Reason').fill('caller is away');
  await page.getByRole('button', { name: 'Cancel appointment' }).click();
  await expect(row).toContainText('Cancelled: caller is away');
  await expect(counts).toContainText('Cancellations: 1');
  await expect(counts).toContainText('Reminders queued: 2'); // an SMS each: Caspian has no email
  await expect(slot).toBeVisible();
  await disableDoctor(page, doctor.email);
});

test('E05-REQ-03: a new patient keeps the 30-minute visit while another time is picked', async ({
  page,
}) => {
  const patient = {
    id: 1,
    first_name: 'Synthia',
    last_name: 'Mockperson',
    date_of_birth: '1990-02-03',
    phone: '+13125550150',
  };
  await page.route('**/patients', (route) => route.fulfill({ status: 201, json: patient }));
  await page.goto('/');
  await logIn(page, RECEPTIONIST);
  await page.getByLabel('Day', { exact: true }).fill(unusedMonday());
  const slot = (time: string) =>
    page.getByRole('button', { name: `Book ${time} with Dr. Aisha Rahman` });
  await slot('15:00').click();
  await expect(page.getByText('Picked: Dr. Aisha Rahman')).toBeVisible();
  await page.getByLabel('Last name').fill(`Mockperson${Date.now()}`);
  await page.getByLabel('Date of birth').fill(patient.date_of_birth);
  await page.getByRole('button', { name: 'Find by name' }).click();
  await page.getByRole('button', { name: 'Register a new patient' }).click();
  await page.getByLabel('First name').fill(patient.first_name);
  await page.getByLabel(/^Phone/).fill('312 555 0150');
  await page.getByLabel('Reason for visit').fill('Sore throat');
  await page.getByLabel(/^Allergies/).fill('none known');
  await page.getByLabel('Emergency contact name').fill('Mock Testperson');
  await page.getByLabel('Emergency contact phone').fill('312 555 0151');
  await page.getByRole('button', { name: 'Register', exact: true }).click();
  await expect(page.getByLabel('Length')).toHaveValue('30');

  await page.getByRole('button', { name: 'Back to the day' }).click();
  await expect(page.getByText('Pick a free time for Synthia Mockperson')).toBeVisible();
  await slot('15:30').click();
  await expect(page.getByLabel('Start')).toHaveValue('15:30');
  await expect(page.getByLabel('Length')).toHaveValue('30');

  // The menu link of the open page leads back to the day, without the patient.
  await page.getByRole('link', { name: 'Appointments' }).click();
  await expect(page.getByRole('heading', { name: 'Free times' })).toBeVisible();
  await expect(page.getByText('Pick a free time for')).toHaveCount(0);
});

test('the day still opens when the free times and counts fail', async ({ page }) => {
  await page.route('**/dashboard/**', (route) => route.abort());
  await page.goto('/');
  await logIn(page, ADMIN);
  await expect(page.getByText('Could not load the counts.')).toBeVisible();
  await expect(page.getByText('Could not load the free times.')).toBeVisible();
  await expect(page.getByText('Could not load the appointments.')).toHaveCount(0);
});
