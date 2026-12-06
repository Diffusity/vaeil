import { expect, test } from '@playwright/test';

const pixel = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC', 'base64');

async function openPhotos(page, baseURL, member = 'matching-a') {
  const session = await page.request.post('/api/sessions', { headers: { Origin: baseURL },
    data: { email: member + '@example.invalid', password: 'Fictional chat password' } });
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

test('owner inspects, designates, replaces and removes a private photo', async ({ page, request, baseURL }) => {
  const collection = await openPhotos(page, baseURL, 'matching-b');
  const file = { name: 'landscape.png', mimeType: 'image/png', buffer: pixel };
  await collection.getByLabel('Add photos').setInputFiles(file);
  const preview = collection.getByRole('button', { name: 'View private photo 1' });
  await expect(preview).toBeVisible();
  await preview.click();
  const viewer = page.getByRole('dialog', { name: 'Photo details' });
  const picture = viewer.getByRole('img', { name: 'Full-size private photo' });
  const url = await picture.getAttribute('src');
  expect(await (await page.request.get(url)).body()).toEqual(pixel);
  await viewer.getByRole('button', { name: 'Make primary' }).click();
  await expect(viewer.getByText('Primary photo', { exact: true })).toBeVisible();
  await page.reload();
  await expect(collection.getByText('Primary photo', { exact: true })).toBeVisible();
  await preview.click();
  const headers = { Origin: baseURL };
  expect((await request.post('/api/sessions', { headers, data: {
    email: 'matching-a@example.invalid', password: 'Fictional chat password'
  } })).ok()).toBeTruthy();
  expect((await request.get(url)).status()).toBe(404);
  expect((await request.put(url + '/primary', { headers })).status()).toBe(404);
  expect((await request.put(url, { headers: { ...headers, 'Content-Type': file.mimeType }, data: pixel })).status()).toBe(404);
  expect((await request.delete(url, { headers })).status()).toBe(404);
  await viewer.getByLabel('Replace photo').setInputFiles({ ...file, buffer: Buffer.from('invalid') });
  await expect(viewer.getByRole('alert')).toBeVisible();
  expect(await (await page.request.get(url)).body()).toEqual(pixel);
  const replacement = await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 4; canvas.height = 3;
    return canvas.toDataURL('image/png').split(',')[1];
  });
  await viewer.getByLabel('Replace photo').setInputFiles({ ...file, buffer: Buffer.from(replacement, 'base64') });
  await expect.poll(() => picture.evaluate(image => image.naturalWidth)).toBe(4);
  await expect(viewer.getByText('Primary photo', { exact: true })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(preview).toBeFocused();
  await preview.click();
  let firstRemoval = true;
  await page.route('**/api/me/photos/*', async route => {
    if (route.request().method() === 'DELETE' && firstRemoval) {
      firstRemoval = false;
      expect((await route.fetch()).status()).toBe(204);
      await route.abort('failed');
    } else await route.continue();
  });
  await viewer.getByRole('button', { name: 'Remove photo' }).click();
  await viewer.getByRole('button', { name: 'Confirm removal' }).click();
  await expect(viewer.getByRole('alert')).toBeVisible();
  await viewer.getByRole('button', { name: 'Confirm removal' }).click();
  await expect(collection.getByText('0 of 6 photos uploaded')).toBeVisible();
  expect((await page.request.get(url)).status()).toBe(404);
  await page.reload();
  await expect(collection.getByText('0 of 6 photos uploaded')).toBeVisible();
});
