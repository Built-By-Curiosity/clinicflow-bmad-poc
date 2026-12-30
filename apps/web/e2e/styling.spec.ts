import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import { switchTo } from './doctors';
import { ADMIN, DOCTOR, RECEPTIONIST, logIn, menu } from './staff';

const WIDTHS = [1280, 768];

/** A wide table may scroll inside its own area, but the page itself must not. */
async function expectNoSidewaysScroll(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    const tooWide = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(tooWide, `${page.url()} at ${width} px`).toBeLessThanOrEqual(0);
  }
}

test('CLIN-12: every page marks its menu item and fits the window', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible();
  await expectNoSidewaysScroll(page);
  await logIn(page, RECEPTIONIST);
  for (const email of [RECEPTIONIST, DOCTOR, ADMIN]) {
    if (email !== RECEPTIONIST) await switchTo(page, email);
    await expect(menu(page).first()).toHaveAttribute('aria-current', 'page');
    for (const link of await menu(page).all()) {
      await link.click();
      await expect(link).toHaveAttribute('aria-current', 'page');
      // Bold and underlined, so the mark does not depend on colour.
      await expect(link).toHaveCSS('font-weight', '600');
      await expect(link).not.toHaveCSS('border-bottom-color', 'rgba(0, 0, 0, 0)');
      await expect(page.locator('nav [aria-current]')).toHaveCount(1);
      await expect(page.getByText('Loading…')).toHaveCount(0);
      await expectNoSidewaysScroll(page);
    }
  }
});

test('CLIN-12: long names and reasons scroll inside the table, not the page', async ({ page }) => {
  await page.route(/\/appointments\?/, (route) =>
    route.fulfill({
      json: [
        {
          id: 1,
          patient_id: 1,
          patient_name: 'Longname'.repeat(25),
          doctor_id: 1,
          doctor_name: 'Dr. Mockperson',
          starts_at: '2030-01-07T15:00:00Z',
          length_minutes: 15,
          status: 'cancelled',
          cancel_reason: 'The caller is away. '.repeat(25),
          cancelled_late: false,
        },
      ],
      headers: { 'access-control-allow-origin': '*' },
    }),
  );
  await page.goto('/');
  await logIn(page, RECEPTIONIST);
  await expect(page.getByRole('row', { name: 'Longname' }).first()).toBeVisible();
  await expectNoSidewaysScroll(page);
  const scrolls = await page
    .locator('.table-scroll')
    .first()
    .evaluate((el) => el.scrollWidth > el.clientWidth);
  expect(scrolls).toBe(true);
});

test('CLIN-12: refusal, warning and success differ in more than colour', async ({ page }) => {
  const sign = (role: 'alert' | 'status') =>
    page.getByRole(role).evaluate((el) => getComputedStyle(el, '::before').content);
  await page.goto('/#/book');
  await logIn(page, RECEPTIONIST);

  await page.getByLabel('Phone', { exact: true }).fill('12');
  await page.getByRole('button', { name: 'Find by phone' }).click();
  await expect(page.getByRole('alert')).toHaveText('Not searched: check the phone number.');
  expect(await sign('alert')).toContain('✕');

  // A seeded patient again, so the duplicate warning comes and nobody is registered.
  await page.getByLabel('Last name').fill('Fenwick');
  await page.getByLabel('Date of birth').fill('1984-03-12');
  await page.getByRole('button', { name: 'Find by name' }).click();
  await page.getByRole('button', { name: 'Register a new patient' }).click();
  await expectNoSidewaysScroll(page);
  await page.getByLabel('First name').fill('Odalys');
  await page.getByLabel(/^Phone/).fill('(312) 555-0101');
  await page.getByLabel('Reason for visit').fill('Check-up');
  await page.getByLabel(/^Allergies/).fill('none known');
  await page.getByLabel('Emergency contact name').fill('Corwin Fenwick');
  await page.getByLabel('Emergency contact phone').fill('(312) 555-0121');
  await page.getByRole('button', { name: 'Register', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('already registered');
  expect(await sign('alert')).toContain('⚠');
  await expectNoSidewaysScroll(page);
  await page.getByRole('alert').getByRole('button', { name: /^Book/ }).click();
  await expect(page.getByRole('form', { name: 'Book appointment' })).toBeVisible();
  await expectNoSidewaysScroll(page);

  await switchTo(page, DOCTOR);
  await page.getByRole('link', { name: 'Availability' }).click();
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('status')).toHaveText('Weekly hours saved.');
  expect(await sign('status')).toContain('✓');
});
