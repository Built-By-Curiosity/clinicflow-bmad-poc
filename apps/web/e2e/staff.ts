import type { Page } from '@playwright/test';

// Fictional accounts from apps/api/src/clinicflow_api/seed.py
export const ADMIN = 'morgan.ellis@maplegrove.example.com';
export const DOCTOR = 'aisha.rahman@maplegrove.example.com';
export const RECEPTIONIST = 'priya.nolan@maplegrove.example.com';

export async function logIn(page: Page, email: string, password = process.env.SEED_STAFF_PASSWORD) {
  if (!password) throw new Error('Set SEED_STAFF_PASSWORD in .env');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Log in' }).click();
}

export const menu = (page: Page) =>
  page.getByRole('navigation', { name: 'Main' }).getByRole('link');
