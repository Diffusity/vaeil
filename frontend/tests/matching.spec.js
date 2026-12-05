import { test, expect } from '@playwright/test';

async function login(page, name, password) {
  await page.goto('/');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await page.getByLabel('Email', { exact: true }).fill(name + '@example.invalid');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Sign out', exact: true })).toBeVisible();
}

test('Admin proposes one Match, and only mutual acceptance opens a Conversation', async ({ page, browser }) => {
  const leftContext = await browser.newContext({ baseURL: 'http://127.0.0.1:8765' });
  const left = await leftContext.newPage();
  const right = await browser.newPage({ baseURL: 'http://127.0.0.1:8765' });
  try {
    await login(page, 'browser.admin', 'Fictional admin password');
    await page.getByRole('button', { name: 'Propose Matches', exact: true }).click({ timeout: 3500 });
    await expect(page.getByText('1 Match proposed.', { exact: true })).toBeVisible();
    await login(left, 'matching-a', 'Fictional chat password');
    await login(right, 'matching-b', 'Fictional chat password');
    for (const member of [left, right]) {
      await member.getByRole('button', { name: 'Matches', exact: true }).click();
    }
    const leftMatches = left.getByRole('region', { name: 'Matches', exact: true });
    const rightMatches = right.getByRole('region', { name: 'Matches', exact: true });
    await expect(leftMatches.getByText('Watchtower', { exact: true })).toBeVisible();
    const openDetails = leftMatches.getByRole('button', { name: 'View Match with Watchtower' });
    await openDetails.click({ timeout: 4500 });
    const sheet = left.getByRole('dialog', { name: 'Watchtower' });
    await expect(sheet.getByText('Values Profile', { exact: true })).toBeVisible();
    await expect(sheet.getByText('<b>Quiet afternoons.</b>', { exact: true })).toBeVisible();
    await expect(sheet.locator('b')).toHaveCount(0);
    await expect(sheet).not.toContainText(/FictionalOrchard|matching-b@example\.invalid|2000-01-01/);
    await sheet.getByRole('button', { name: 'Report Match' }).click();
    await sheet.getByLabel('Report reason').selectOption('scam');
    await sheet.getByRole('button', { name: 'Send Report' }).click();
    await expect(sheet.getByRole('status')).toHaveText('Report sent.');
    await page.getByRole('button', { name: 'Refresh queues' }).click();
    const reports = page.getByRole('region', { name: 'Reports', exact: true });
    const proposalReport = reports.getByRole('listitem').filter({ hasText: 'Scam' }).filter({ hasText: /Match / });
    await expect(proposalReport).toBeVisible();
    await proposalReport.getByRole('button', { name: 'Approve', exact: true }).click();
    await expect(proposalReport).toHaveCount(0);
    await left.keyboard.press('Escape');
    await expect(sheet).toBeHidden();
    await expect(openDetails).toBeFocused();
    await openDetails.click();
    await expect(sheet.getByRole('button', { name: 'Accept Match' })).toBeDisabled();
    await sheet.getByRole('button', { name: 'Read Match explanation' }).click({ timeout: 5000 });
    await expect(sheet.getByRole('button', { name: 'Accept Match' })).toBeDisabled();
    await sheet.getByRole('button', { name: 'I’ve reviewed this' }).click();
    await sheet.getByRole('button', { name: 'Accept Match' }).click();
    await expect(sheet).toBeHidden();
    await expect(leftMatches.getByText('Waiting for the other Member.')).toBeVisible();
    await left.goto('/');
    await expect(left.getByRole('button', { name: 'Home', exact: true })).toHaveAttribute('aria-pressed', 'true');
    await left.getByRole('button', { name: 'Matches', exact: true }).click();
    await expect(leftMatches.getByText('Waiting for the other Member.')).toBeVisible();
    await expect(leftMatches.getByRole('link', { name: 'Open Conversation' })).toHaveCount(0);
    const stale = await left.context().newPage();
    await stale.goto('/#matches');
    await stale.getByRole('button', { name: 'View Match with Watchtower' }).click();
    const staleSheet = stale.getByRole('dialog', { name: 'Watchtower' });
    await rightMatches.getByRole('button', { name: 'View Match with Horizon' }).click();
    const rightSheet = right.getByRole('dialog', { name: 'Horizon' });
    await expect(rightSheet.getByRole('button', { name: 'Accept Match' })).toBeDisabled();
    await rightSheet.getByRole('button', { name: 'Read Match explanation' }).click();
    await rightSheet.getByRole('button', { name: 'I’ve reviewed this' }).click();
    await rightSheet.getByRole('button', { name: 'Accept Match' }).click();
    const rightLink = rightMatches.getByRole('link', { name: 'Open Conversation' });
    await expect(rightLink).toBeVisible();
    await leftMatches.getByRole('button', { name: 'Refresh Matches' }).click();
    const leftLink = leftMatches.getByRole('link', { name: 'Open Conversation' });
    await expect(leftLink).toHaveAttribute('href', await rightLink.getAttribute('href'));
    await leftLink.click();
    await expect(left.getByRole('region', { name: 'Conversation', exact: true })).toBeVisible();
    await staleSheet.getByRole('button', { name: 'Block Match' }).click();
    await staleSheet.getByRole('button', { name: 'Confirm Block' }).click();
    await expect(stale.getByText('No Matches yet.')).toBeVisible();
    await rightMatches.getByRole('button', { name: 'Refresh Matches' }).click();
    await expect(rightMatches.getByText('No Matches yet.')).toBeVisible();
  } finally { await leftContext.close(); await right.close(); }
});

test('a delayed Matches session error cannot sign out a newer Member', async ({ page }) => {
  await page.addInitScript(() => {
    const original = window.fetch.bind(window);
    let first = true;
    window.fetch = async (path, options) => {
      if (path !== '/api/me/matches' || !first) return original(path, options);
      first = false;
      const response = await original(path, { ...options, signal: undefined });
      setTimeout(() => { document.body.dataset.oldMatchResponse = String(response.status); }, 0);
      return response;
    };
  });
  let release;
  const hold = new Promise(resolve => { release = resolve; });
  let intercept;
  const started = new Promise(resolve => { intercept = resolve; });
  let first = true;
  await page.route('**/api/me/matches', async route => {
    if (!first) return route.continue();
    first = false;
    intercept();
    await hold;
    await route.fulfill({ status: 401, json: { reason: 'invalid_credentials' } });
  });
  const signInOnCurrentPage = async name => {
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await page.getByLabel('Email', { exact: true }).fill(name + '@example.invalid');
    await page.getByLabel('Password', { exact: true }).fill('Fictional chat password');
    await page.getByRole('button', { name: 'Continue', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Sign out', exact: true })).toBeVisible();
  };
  try {
    await page.goto('/');
    await signInOnCurrentPage('browser-a');
    await page.getByRole('button', { name: 'Matches', exact: true }).click();
    await started;
    await page.getByRole('button', { name: 'Sign out', exact: true }).click();
    await signInOnCurrentPage('browser-b');
    await expect(page.getByRole('button', { name: 'Home', exact: true })).toHaveAttribute('aria-pressed', 'true');
    await page.getByRole('button', { name: 'Matches', exact: true }).click();
    release();
    await expect(page.locator('body')).toHaveAttribute('data-old-match-response', '401');
    await expect(page.getByRole('region', { name: 'Matches', exact: true })).toBeVisible();
    await expect(page.getByText('Your session has expired. Please sign in again.')).toHaveCount(0);
  } finally { release(); }
});
