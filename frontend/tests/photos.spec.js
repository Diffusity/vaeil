import { expect, test } from '@playwright/test';

const pixel = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC', 'base64');

async function openPhotos(page, baseURL) {
  const session = await page.request.post('/api/sessions', { headers: { Origin: baseURL },
    data: { email: 'matching-a@example.invalid', password: 'Fictional chat password' } });
  expect(session.ok()).toBeTruthy();
  await page.goto('/#profile');
  return page.getByRole('region', { name: 'Private photos' });
}

test('owner retries a single photo after a lost upload response and keeps the other successful tiles', async ({ page, baseURL }) => {
  const collection = await openPhotos(page, baseURL);
  await expect(collection).toBeVisible();
  let first = true;
  await page.route('**/api/me/photos', async route => {
    if (route.request().method() === 'POST' && first) {
      first = false;
      const stored = await route.fetch();
      expect(stored.status()).toBe(201);
      await route.abort('failed');
    } else await route.continue();
  });
  await collection.getByLabel('Add photos').setInputFiles(['a.png', 'b.png'].map(name => ({
    name, mimeType: 'image/png', buffer: pixel
  })));
  await expect(collection.getByText('1 of 6 photos uploaded')).toBeVisible();
  const existing = await collection.getByRole('img').getAttribute('src');
  await collection.getByRole('button', { name: /Retry/ }).click();
  await expect(collection.getByText('2 of 6 photos uploaded')).toBeVisible();
  await page.reload();
  await expect(collection.getByText('2 of 6 photos uploaded')).toBeVisible();
  await expect(collection.locator('img')).toHaveCount(2);
  await expect(collection.locator('img').filter({ visible: true })).toHaveCount(2);
  expect(await collection.locator('img').evaluateAll(images => images.map(image => image.getAttribute('src')))).toContain(existing);
});
