import { expect, test } from '@playwright/test';

test('Member chooses which recording to transcribe and reviews it before saving', async ({ page, baseURL }) => {
  const login = await page.request.post('/api/sessions', {
    headers: { Origin: baseURL },
    data: { email: 'browser-a@example.invalid', password: 'Fictional chat password' },
  });
  expect(login.ok()).toBeTruthy();
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: async () => new MediaStream() });
    window.MediaRecorder = class {
      static isTypeSupported() { return true; }
      constructor(stream) { this.stream = stream; }
      start() { this.state = 'recording'; }
      stop() {
        this.state = 'inactive';
        this.ondataavailable({ data: new Blob(['fictional recording']) });
        this.onstop();
      }
    };
  });
  await page.route('**/api/me/interview', async route => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...await response.json(), voice_available: true } });
  });
  let transcriptions = 0;
  await page.route('**/api/me/interview/voice/transcribe', async route => {
    transcriptions += 1;
    expect(route.request().headers()['x-vaeil-voice-consent']).toBe('yes');
    await route.fulfill({ json: { transcript: 'I enjoy quiet walks.' } });
  });
  await page.goto('/#profile');
  const interview = page.getByRole('region', { name: 'Private interview', exact: true });
  const start = interview.getByRole('button', { name: 'Start recording', exact: true });
  const stop = interview.getByRole('button', { name: 'Stop recording', exact: true });
  await expect(start).toBeDisabled();
  await interview.getByRole('checkbox', { name: /send my selected recording/i }).check();
  await start.click();
  await stop.click();
  await interview.getByRole('button', { name: 'Discard recording', exact: true }).click();
  expect(transcriptions).toBe(0);
  await start.click();
  await stop.click();
  await interview.getByRole('button', { name: 'Transcribe recording', exact: true }).click();
  await expect(interview.getByText('I enjoy quiet walks.', { exact: true })).toBeVisible();
  const answer = interview.getByRole('textbox');
  await expect(answer).toHaveValue('');
  await interview.getByRole('button', { name: 'Use transcription', exact: true }).click();
  await expect(answer).toHaveValue('I enjoy quiet walks.');
  expect(transcriptions).toBe(1);
});

test('AI coaching uses the displayed fictional example without sending a draft', async ({ page, baseURL }) => {
  const login = await page.request.post('/api/sessions', {
    headers: { Origin: baseURL },
    data: { email: 'browser-a@example.invalid', password: 'Fictional chat password' },
  });
  expect(login.ok()).toBeTruthy();
  await page.route('**/api/me/interview', async route => {
    const response = await route.fetch();
    await route.fulfill({ response, json: {
      ...await response.json(), coaching_example: 'I would invite a Match for a quiet walk.',
    } });
  });
  await page.route('**/api/me/interview/coaching/example', async route => {
    expect(route.request().postData()).toBeNull();
    await route.fulfill({ json: { suggestion: 'Suggest a time and make it easy to decline.' } });
  });
  await page.goto('/#profile');
  const interview = page.getByRole('region', { name: 'Private interview', exact: true });
  const answer = interview.getByRole('textbox');
  await answer.fill('Private draft answer');
  const coaching = interview.getByRole('group', { name: 'AI coaching practice' });
  await expect(coaching.getByText(/fictional example/i)).toBeVisible();
  await coaching.getByRole('button', { name: 'Get a coaching suggestion' }).click();
  await expect(coaching.getByRole('status')).toHaveText('Suggest a time and make it easy to decline.');
  await expect(answer).toHaveValue('Private draft answer');
});
