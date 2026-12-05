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
  const staleTab = await page.context().newPage();
  await staleTab.goto('/#profile');
  const stale = staleTab.getByRole('region', { name: 'Private interview' });
  await stale.getByRole('textbox').fill('Draft from the old interview.');
  await interview.getByRole('button', { name: 'Delete transcript', exact: true }).click({ timeout: 3000 });
  await interview.getByRole('button', { name: 'Cancel', exact: true }).click();
  await expect(interview.getByText(answer, { exact: true })).toBeVisible();
  await interview.getByRole('button', { name: 'Delete transcript', exact: true }).click();
  await interview.getByRole('button', { name: 'Confirm deletion', exact: true }).click();
  await expect(interview.getByRole('status')).toHaveText('Your transcript was deleted.');
  await expect(interview.getByText(answer, { exact: true })).toHaveCount(0);
  await stale.getByRole('button', { name: 'Save answer' }).click();
  await stale.getByRole('button', { name: 'Refresh interview' }).click();
  await expect(stale.getByRole('textbox')).toHaveValue('');
  await staleTab.close();
  await page.reload();
  await expect(interview.getByRole('textbox')).toHaveAccessibleName('What is something you value doing with the people closest to you?');
  await expect(interview.getByText('Review my transcript', { exact: true })).toHaveCount(0);
});

test('saving an interview answer locks the composer until the request completes', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await page.getByLabel('Email', { exact: true }).fill('browser-a@example.invalid');
  await page.getByLabel('Password', { exact: true }).fill('Fictional chat password');
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await page.getByRole('button', { name: 'Your profile', exact: true }).click();
  const interview = page.getByRole('region', { name: 'Private interview', exact: true });
  let finish;
  const pending = new Promise(resolve => { finish = resolve; });
  await page.route('**/api/me/interview/answers', async route => {
    await pending;
    await route.fallback();
  });
  const input = interview.getByRole('textbox');
  await input.fill('I make time for close friends.');
  await interview.getByRole('button', { name: 'Save answer' }).click();
  try {
    await expect(input).toBeDisabled();
  } finally {
    finish();
  }
  await expect(input).toBeEnabled();
});
