import { test, expect } from '@playwright/test';

test('walks through a fictional Match on the live app origin without API writes', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Explore interactive demo' }).click();
  await expect(page).toHaveURL(/\/demo$/);
  await expect(page.getByText(/demo mode.*fictional data/i)).toBeVisible();
  const requests = [];
  page.on('request', request => requests.push(request.url()));
  await page.getByRole('combobox', { name: 'Screen', exact: true }).selectOption('reveal');
  await expect(page.getByText('Reveal requires an open Conversation.')).toBeVisible();
  await page.getByRole('combobox', { name: 'Screen', exact: true }).selectOption('home');
  await page.getByRole('button', { name: 'Review Match' }).click();
  await expect(page.getByRole('button', { name: 'Accept Match' })).toBeDisabled();
  await page.getByRole('button', { name: 'Read Match explanation' }).click();
  await page.getByRole('button', { name: 'Accept Match' }).click();
  await page.getByRole('button', { name: 'Simulate their acceptance' }).click();
  await page.getByRole('button', { name: 'Open Conversation', exact: true }).click();
  await page.getByRole('textbox', { name: 'Message' }).fill('What book are you reading?');
  await page.getByRole('button', { name: 'Send Message' }).click();
  await expect(page.getByRole('list', { name: 'Messages' })).toContainText('What book are you reading?');
  await page.getByRole('button', { name: 'Start voice call' }).click();
  await page.getByRole('button', { name: 'Mute', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Unmute', exact: true })).toBeFocused();
  await page.getByRole('button', { name: 'Reset demo' }).click();
  await expect(page.getByRole('heading', { name: 'A Match to consider' })).toBeVisible();
  expect(requests).toEqual([]);
  await page.getByRole('link', { name: 'Back to Vaeil' }).click();
  await expect(page).toHaveURL(/\/$/);
});

test('renders the real anonymous endpoint without private canaries', async ({ page }) => {
  const response = page.waitForResponse('**/api/demo/member');
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Comet' })).toBeVisible();
  const payload = await (await response).text();
  await expect(page.getByText('Honesty', { exact: true })).toBeVisible();
  await expect(page.getByText(/demo only.*don.t enter real personal details/i)).toBeVisible();
  const visible = await page.locator('body').innerText();
  for (const canary of ['DemoPrivateNameZXQ', 'demo-private-zxq@example.invalid', '+919876543210', '1987-03-14']) {
    expect(payload + visible).not.toContain(canary);
  }
});

test('shows loading, then the actual endpoint result', async ({ page }) => {
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  await page.route('**/api/demo/member', async route => { await gate; await route.continue(); });
  await page.goto('/');
  try {
    await expect(page.getByRole('status')).toHaveText('Loading the fictional Values Profile…');
  } finally { release(); }
  await expect(page.getByRole('heading', { name: 'Comet' })).toBeVisible();
});

test('shows a retry-friendly HTTP failure and recovers', async ({ page }) => {
  await page.route('**/api/demo/member', route => route.fulfill({ status: 503, body: 'unavailable' }));
  await page.goto('/');
  await expect(page.getByRole('alert')).toContainText('Could not load the demo');
  await page.unroute('**/api/demo/member');
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByRole('heading', { name: 'Comet' })).toBeVisible();
});

test('invalid success payload is handled as a load failure', async ({ page }) => {
  await page.route('**/api/demo/member', route => route.fulfill({
    status: 200, contentType: 'application/json', body: JSON.stringify({ legal_name: 'UnexpectedPrivateCanary' }),
  }));
  await page.goto('/');
  await expect(page.getByRole('alert')).toContainText('Could not load the demo');
  await expect(page.locator('body')).not.toContainText('UnexpectedPrivateCanary');
});
