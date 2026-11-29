import { test, expect } from '@playwright/test';

test('Member resumes the adaptive private interview after leaving the profile', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await page.getByLabel('Email', { exact: true }).fill('browser-a@example.invalid');
  await page.getByLabel('Password', { exact: true }).fill('Fictional chat password');
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  const profile = page.getByRole('button', { name: 'Your profile', exact: true });
  await profile.click();
  const interview = page.getByRole('region', { name: 'Private interview', exact: true });
  const answer = 'I value spending time in the garden.';
  await interview.getByRole('textbox').fill(answer);
  await interview.getByRole('button', { name: 'Save answer' }).click();
  await expect(interview.getByRole('textbox')).toHaveAccessibleName(new RegExp(answer));
  await page.getByRole('button', { name: 'Home', exact: true }).click();
  await expect(interview).toHaveCount(0);
  await profile.click();
  await expect(interview.getByRole('textbox')).toHaveAccessibleName(new RegExp(answer));
  await interview.getByText('Review my transcript', { exact: true }).click();
  await expect(interview.getByText(answer, { exact: true })).toBeVisible();
});
