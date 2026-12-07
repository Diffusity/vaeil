import { useEffect, useRef, useState } from 'react';

export function InterviewCoaching({ example, onSessionExpired }: {
  example: string;
  onSessionExpired: () => void;
}) {
  const [suggestion, setSuggestion] = useState('');
  const [status, setStatus] = useState<'idle' | 'loading' | 'unavailable'>('idle');
  const active = useRef<AbortController | null>(null);

  useEffect(() => () => active.current?.abort(), []);

  async function generate() {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setSuggestion('');
    setStatus('loading');
    try {
      const response = await fetch('/api/me/interview/coaching/example', {
        method: 'POST', signal: controller.signal, cache: 'no-store',
      });
      if (controller.signal.aborted) return;
      if (response.status === 401) {
        setStatus('idle');
        onSessionExpired();
        return;
      }
      if (!response.ok) throw new Error();
      const { suggestion: text } = await response.json();
      if (controller.signal.aborted) return;
      if (typeof text !== 'string' || !text.trim()) throw new Error();
      setSuggestion(text);
      setStatus('idle');
    } catch {
      if (!controller.signal.aborted) setStatus('unavailable');
    } finally {
      active.current = null;
    }
  }

  return <fieldset>
    <legend>AI coaching practice</legend>
    <p>Fictional example: {example}</p>
    <button type="button" disabled={status === 'loading'} onClick={() => void generate()}>
      Get a coaching suggestion
    </button>
    {status === 'loading' && <p role="status">Generating a suggestion…</p>}
    {status === 'unavailable' && <p role="alert">Coaching is temporarily unavailable. Try again later.</p>}
    {suggestion && <p role="status">{suggestion}</p>}
  </fieldset>;
}
