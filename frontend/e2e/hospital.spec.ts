import { expect, Page, test } from '@playwright/test';

async function loginAs(page: Page, role: 'Doctor' | 'Nurse' | 'Secretary') {
  await page.goto('/login');
  await page.getByRole('button', { name: role }).click();
  await page.waitForURL('/');
}

async function openPatient(page: Page, name: string) {
  await page.getByRole('row', { name }).click();
  await expect(page.getByRole('heading', { name })).toBeVisible();
}

const timeline = (page: Page) => page.locator('app-timeline li');

test('a nurse marks a medication as given and sees it on the timeline', async ({ page }) => {
  await loginAs(page, 'Nurse');
  await openPatient(page, 'Rivka Shapiro');

  const furosemide = page.locator('app-prescriptions .item', { hasText: 'Furosemide' });
  await furosemide.getByRole('button', { name: 'Mark as given' }).click();

  await expect(timeline(page).first()).toContainText('Given Furosemide 40 mg');
  await expect(timeline(page).first()).toContainText('Joy Cohen');
});

test('a doctor prescribes and changes the diagnosis', async ({ page }) => {
  await loginAs(page, 'Doctor');
  await openPatient(page, 'Moshe Biton');

  await page.getByRole('button', { name: 'Prescribe' }).click();
  const form = page.locator('app-prescription-form');
  await form.getByLabel('Drug').fill('Paracetamol');
  await form.getByLabel('Dose').fill('1 g');
  await form.getByLabel('Route').fill('PO');
  await form.getByLabel('Frequency').fill('every 6 hours');
  await form.getByRole('button', { name: 'Prescribe' }).click();
  await expect(timeline(page).first()).toContainText(
    'Prescribed Paracetamol 1 g PO, every 6 hours',
  );

  // a new text every run, because saving the same diagnosis adds no event
  const diagnosis = `Pneumonia, improving (${Date.now()})`;
  await page.getByRole('button', { name: 'Change' }).click();
  await page.getByLabel('Diagnosis').fill(diagnosis);
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(timeline(page).first()).toContainText(`Diagnosis changed to: ${diagnosis}`);
});

test('a secretary adds a patient, has no medical actions, and discharges them', async ({
  page,
}) => {
  const nationalId = String(Math.floor(Math.random() * 1e9)).padStart(9, '0');

  await loginAs(page, 'Secretary');
  await page.getByRole('link', { name: 'Add patient' }).click();
  await page.getByLabel('First name').fill('Ruth');
  await page.getByLabel('Last name').fill('Tester');
  await page.getByLabel('ID number').fill(nationalId);
  await page.getByLabel('Birth date').fill('1990-05-17');
  await page.getByText('Female', { exact: true }).click();
  await page.getByText('Clalit', { exact: true }).click();
  await page.getByText('Emergency', { exact: true }).click();
  await page.getByLabel('Initial diagnosis').fill('Observation');
  await page.getByRole('button', { name: 'Add patient' }).click();
  await expect(page.getByRole('heading', { name: 'Ruth Tester' })).toBeVisible();

  await expect(page.getByRole('button', { name: 'Prescribe' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Change' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Record visit' })).toHaveCount(0);

  await page.getByRole('button', { name: 'Discharge' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Discharge patient' }).click();
  await expect(page.getByText('Patient discharged')).toBeVisible();
  await expect(page.getByRole('row', { name: nationalId })).toHaveCount(0);
});
