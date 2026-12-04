import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';

type Interview = { question: string; transcript: { question: string; answer: string }[] };

export function InterviewPanel({ onSessionExpired }: { onSessionExpired: () => void }) {
  const [interview, setInterview] = useState<Interview | null>(null);
  const [answer, setAnswer] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const active = useRef<AbortController | null>(null);
  const expired = useRef(onSessionExpired);
  expired.current = onSessionExpired;

  async function request(method: 'GET' | 'POST') {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setBusy(true);
    setError('');
    try {
      const submitting = method === 'POST';
      const response = await fetch('/api/me/interview' + (submitting ? '/answers' : ''), {
        method, signal: controller.signal, cache: 'no-store',
        headers: submitting ? { 'Content-Type': 'application/json' } : undefined,
        body: submitting ? JSON.stringify({ answer, expected_turn: interview?.transcript.length }) : undefined,
      });
      if (controller.signal.aborted) return;
      if (response.status === 401) { expired.current(); return; }
      if (response.status === 409) {
        setError('Your interview changed in another session. Refresh before answering.');
        return;
      }
      if (!response.ok) throw new Error();
      const next: Interview = await response.json();
      if (controller.signal.aborted) return;
      setInterview(next);
      if (submitting) setAnswer('');
    } catch {
      if (!controller.signal.aborted) setError('Your interview could not be loaded or saved. Please retry.');
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  useEffect(() => {
    void request('GET');
    return () => active.current?.abort();
  }, []);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!busy && answer.trim()) void request('POST');
  }

  return <section aria-labelledby="interview-title">
    <h2 id="interview-title">Private interview</h2>
    {error && <p role="alert">{error} <button type="button" onClick={() => void request('GET')}>Refresh interview</button></p>}
    {interview && <>
      {interview.transcript.length > 0 && <details><summary>Review my transcript</summary>
        <ol>{interview.transcript.map((turn, index) => <li key={index}><p>{turn.question}</p><p>{turn.answer}</p></li>)}</ol>
      </details>}
      <form onSubmit={submit}>
        <label htmlFor="interview-answer">{interview.question}</label>
        <textarea id="interview-answer" maxLength={2000} value={answer} onChange={e => setAnswer(e.target.value)} disabled={busy} required />
        <button type="submit" disabled={busy || !answer.trim()}>Save answer</button>
      </form>
    </>}
  </section>;
}
