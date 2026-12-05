import { test, expect } from '@playwright/test';

test.use({ timezoneId: 'UTC', locale: 'en-US' });

test('reads older delivered Messages by date and returns to the latest Message', async ({ page, baseURL }) => {
  const login = await page.request.post('/api/sessions', {
    headers: { Origin: baseURL },
    data: { email: 'reveal-a@example.invalid', password: 'Fictional chat password' },
  });
  expect(login.ok()).toBe(true);
  await page.goto('/?conversation=reveal-conversation');
  const history = page.getByRole('log', { name: 'Delivered Messages' });
  await expect(history.getByText('Timeline note 20.', { exact: true })).toBeVisible();
  await expect(history.getByText('Timeline note 01.', { exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Load older Messages' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Loaded 8 older Messages.' })).toBeVisible();
  const oldest = history.getByRole('article', { name: 'Your Message' }).filter({ hasText: 'Timeline note 01.' });
  const newest = history.getByRole('article', { name: 'Partner’s Message' }).filter({ hasText: 'Timeline note 20.' });
  await expect(oldest).toBeInViewport();
  await expect(history.getByRole('heading')).toHaveCount(2);
  await expect(oldest.locator('time')).toHaveText(/^12:00\s+pm$/i);
  await expect(newest.locator('time')).toHaveText(/^12:19\s+pm$/i);
  const rows = await history.getByRole('article').allTextContents();
  expect(rows).toHaveLength(20);
  expect(rows[0]).toContain('Timeline note 01.');
  expect(rows[19]).toContain('Timeline note 20.');
  expect(await newest.evaluate(el => el.getBoundingClientRect().left)).toBeLessThan(
    await oldest.evaluate(el => el.getBoundingClientRect().left));
  await page.getByRole('button', { name: 'Jump to recent' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Showing the most recent Messages.' })).toBeVisible();
  await expect(newest).toBeInViewport();
});
