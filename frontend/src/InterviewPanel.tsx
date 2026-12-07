import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { ProfileSummary } from './ProfileSummary';
import { InterviewVoice } from './InterviewVoice';
import { InterviewCoaching } from './InterviewCoaching';

type Interview = { question: string; transcript: { question: string; answer: string; correct_turn?: number }[]; generation: number; voice_available?: boolean; voice_provider?: string; voice_consent?: string; spoken_prompt?: string; coaching_example?: string };

export function InterviewPanel({ onSessionExpired }: { onSessionExpired: () => void }) {
  const [interview, setInterview] = useState<Interview | null>(null);
  const [answer, setAnswer] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const confirmDelete = useRef<HTMLDialogElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const active = useRef<AbortController | null>(null);
  const lastGeneration = useRef<number | null>(null);
  const expired = useRef(onSessionExpired);
  expired.current = onSessionExpired;

  async function request(method: 'GET' | 'POST' | 'DELETE') {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const submitting = method === 'POST';
      const body = submitting ? { answer, expected_turn: interview?.transcript.length, generation: interview?.generation }
        : method === 'DELETE' ? { generation: interview?.generation } : undefined;
      const response = await fetch('/api/me/interview' + (submitting ? '/answers' : ''), {
        method, signal: controller.signal, cache: 'no-store',
        headers: body ? { 'Content-Type': 'application/json' } : undefined,
        body: JSON.stringify(body),
      });
      if (controller.signal.aborted) return;
      if (response.status === 401) { expired.current(); return; }
      if (response.status === 409) {
        setInterview(null);
        setError('Your interview changed in another session. Refresh to continue.');
        return;
      }
      if (!response.ok) throw new Error();
      const next: Interview = await response.json();
      if (controller.signal.aborted) return;
      const generationChanged = lastGeneration.current !== null && lastGeneration.current !== next.generation;
      lastGeneration.current = next.generation;
      setInterview(next);
      if (method !== 'GET' || generationChanged) setAnswer('');
      if (method === 'DELETE') setNotice('Your transcript was deleted.');
    } catch {
      if (!controller.signal.aborted) setError('Your interview request could not be confirmed. Refresh and try again.');
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  useEffect(() => {
    void request('GET');
    return () => active.current?.abort();
  }, []);

  useEffect(() => {
    if (notice) composer.current?.focus();
  }, [notice]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!busy && answer.trim()) void request('POST');
  }

  return <><section aria-labelledby="interview-title">
    <h2 id="interview-title">Private interview</h2>
    {error && <p role="alert">{error} <button type="button" onClick={() => void request('GET')}>Refresh interview</button></p>}
    {notice && <p role="status">{notice}</p>}
    {interview && <>
      {interview.transcript.length > 0 && <details><summary>Review my transcript</summary>
        <ol>{interview.transcript.map((turn, index) => <li key={index}><p>{turn.question}</p><p>{turn.answer}</p></li>)}</ol>
        <button type="button" disabled={busy} onClick={() => confirmDelete.current?.showModal()}>Delete transcript</button>
      </details>}
      <dialog ref={confirmDelete} aria-labelledby="delete-transcript-title" aria-describedby="delete-transcript-description">
        <h3 id="delete-transcript-title">Delete your transcript?</h3>
        <p id="delete-transcript-description">This permanently deletes your saved questions and answers and restarts your interview.</p>
        <button type="button" autoFocus onClick={() => confirmDelete.current?.close()}>Cancel</button>
        <button type="button" onClick={() => {
          confirmDelete.current?.close();
          void request('DELETE');
        }}>Confirm deletion</button>
      </dialog>
      {interview.voice_available && <InterviewVoice key={interview.generation + ':' + interview.transcript.length}
        provider={interview.voice_provider ?? 'Google Cloud'} consentValue={interview.voice_consent ?? 'yes'} fallbackPrompt={interview.spoken_prompt}
        onUseText={text => { setAnswer(text); composer.current?.focus(); }} onSessionExpired={onSessionExpired} />}
      {interview.coaching_example && <InterviewCoaching example={interview.coaching_example}
        onSessionExpired={onSessionExpired} />}
      <form onSubmit={submit}>
        <label htmlFor="interview-answer">{interview.question}</label>
        <textarea ref={composer} id="interview-answer" maxLength={2000} value={answer} onChange={e => setAnswer(e.target.value)} disabled={busy} required />
        <button type="submit" disabled={busy || !answer.trim()}>Save answer</button>
      </form>
    </>}
  </section>
    {interview && <ProfileSummary key={interview.generation} generation={interview.generation}
      transcript={interview.transcript} onCorrected={() => void request('GET')}
      onSessionExpired={onSessionExpired} />}
  </>;
}
