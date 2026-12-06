import { useEffect, useRef, useState } from 'react';

type Version = { version: string; text: string };
type Summaries = { draft: Version | null; approved: Version | null; needs_correction?: true };

export function ProfileSummary({ generation, transcript, onCorrected, onSessionExpired }: {
  generation: number; transcript: { answer: string; correct_turn?: number }[];
  onCorrected: () => void; onSessionExpired: () => void;
}) {
  const [state, setState] = useState<Summaries | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [correcting, setCorrecting] = useState(false);
  const [answer, setAnswer] = useState('');
  const [target, setTarget] = useState('');
  const sources = new Map<number, string>();
  transcript.forEach((turn, ordinal) => sources.set(turn.correct_turn ?? ordinal, turn.answer));
  const hasAnswers = sources.size > 0;
  const pending = useRef<AbortController | null>(null);

  async function request(action: '' | '/draft' | '/approve' = '', body?: object) {
    if (pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError('');
    try {
      const response = await fetch('/api/me/profile-summary' + action, {
        credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
        ...(body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
      });
      if (controller.signal.aborted) return;
      if (response.status === 401 || response.status === 403) { onSessionExpired(); return; }
      if (response.status === 409) {
        setState(null);
        setCorrecting(false);
        setAnswer('');
        setError('Your interview or summary changed. Refresh to review the latest version.');
        onCorrected();
        return;
      }
      if (!response.ok) {
        if (response.status === 400 && action === '/draft') {
          setCorrecting(true);
          setError('Try another description without contact details or your name.');
          return;
        }
        throw new Error('Unavailable');
      }
      const next: Summaries = await response.json();
      if (controller.signal.aborted) return;
      for (const value of [next.draft, next.approved]) {
        if (value !== null && (!value || typeof value.text !== 'string' || typeof value.version !== 'string')) {
          throw new Error('Invalid summary');
        }
      }
      setState(next);
      if (action === '/draft' && correcting) onCorrected();
      setCorrecting(next.needs_correction === true);
      if (next.needs_correction) setError('Correction saved privately. Review any other answers with identifying details.');
      setAnswer('');
      setTarget('');
    } catch {
      if (!controller.signal.aborted) setError('Could not confirm the summary request. Please refresh.');
    } finally {
      if (!controller.signal.aborted) { pending.current = null; setBusy(false); }
    }
  }

  useEffect(() => {
    void request();
    return () => { pending.current?.abort(); pending.current = null; };
  }, []);

  const current = state?.draft ?? state?.approved;
  function generate(correction?: string) {
    void request('/draft', { generation, base_version: current?.version ?? null,
      ...(correction !== undefined && { answer: correction, correct_turn: Number(target || sources.keys().next().value) }) });
  }

  return <section aria-labelledby="profile-summary-heading">
    <h2 id="profile-summary-heading">Profile Summary</h2>
    {state?.approved && <><h3>Published summary</h3><p aria-label="Published summary">{state.approved.text}</p></>}
    {state?.draft && <><h3>Private draft</h3><p aria-label="Private draft">{state.draft.text}</p>
      <p>Approving this text shares it with your Matches.</p>
      <button type="button" disabled={busy} onClick={() => void request('/approve', { version: state.draft!.version })}>
        Approve and publish
      </button></>}
    {state && !hasAnswers && <p>Save an interview answer to generate a draft.</p>}
    {state && hasAnswers && !correcting && (current
      ? <button disabled={busy} type="button" onClick={() => setCorrecting(true)}>Request a correction</button>
      : <button disabled={busy} type="button" onClick={() => generate()}>Generate draft</button>)}
    {state && correcting && <form onSubmit={event => { event.preventDefault(); if (answer.trim()) generate(answer); }}>
      {sources.size > 1 && <label>Answer to correct
        <select required value={target} disabled={busy} onChange={event => setTarget(event.target.value)}>
          <option value="">Choose an interview answer</option>
          {Array.from(sources, ([ordinal, text]) => <option key={ordinal} value={ordinal}>
            {ordinal + 1}. {text.slice(0, 100)}
          </option>)}
        </select>
      </label>}
      <label>What would you like your Matches to know instead?
        <textarea maxLength={2000} required value={answer} disabled={busy} onChange={event => setAnswer(event.target.value)} />
      </label>
      <button type="submit" disabled={busy || !answer.trim()}>Generate revised draft</button>
      <button type="button" disabled={busy} onClick={() => { setCorrecting(false); setAnswer(''); setError(''); }}>Cancel</button>
    </form>}
    {error && <p role="alert">{error} <button type="button" disabled={busy} onClick={() => void request()}>Refresh summary</button></p>}
  </section>;
}
