import { draftKey, readDraft, writeDraft } from './conversationDrafts';
import { RevealPanel } from './RevealPanel';
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import './timeline.css';

type Receipt = { message_id: string; outcome: 'Delivered' | 'Escalated' | 'Withheld';
  reason: string | null; review_state: string; retry_allowed: boolean; can_submit_for_review: boolean };
type Delivered = { message_id: string; sender_id: string; text: string; delivered_at: string };
type View = { delivered: Delivered[]; attempts: Receipt[]; hasOlder: boolean; blocked?: true };
const pageSize = 12;
const dayLabel = new Intl.DateTimeFormat(undefined, { dateStyle: 'long' });
const timeLabel = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' });

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid response');
  return value as Record<string, unknown>;
}

function receipt(value: unknown, conversationId: string): Receipt {
  const data = object(value);
  const states = ['not_submitted', 'pending', 'released', 'discarded'];
  const failures = ['unavailable', 'timeout', 'unreachable', 'busy', 'queue_full', 'malformed', 'review_required'];
  if (typeof data.message_id !== 'string' || !data.message_id || data.conversation_id !== conversationId
      || !['Delivered', 'Escalated', 'Withheld'].includes(String(data.outcome))
      || !states.includes(String(data.review_state)) || typeof data.retry_allowed !== 'boolean'
      || typeof data.can_submit_for_review !== 'boolean') throw new Error('Invalid response');
  const withheld = data.outcome === 'Withheld';
  if ((withheld ? !failures.includes(String(data.reason)) : data.reason !== null)
      || (!withheld && (data.retry_allowed || data.can_submit_for_review))
      || (data.review_state !== 'not_submitted' && (data.retry_allowed || data.can_submit_for_review))
      || (data.can_submit_for_review && !data.retry_allowed)
      || (data.reason === 'review_required' && data.retry_allowed)) throw new Error('Invalid response');
  return { message_id: data.message_id, outcome: data.outcome as Receipt['outcome'],
    reason: data.reason as string | null, review_state: String(data.review_state),
    retry_allowed: data.retry_allowed, can_submit_for_review: data.can_submit_for_review };
}

function conversation(value: unknown, conversationId: string): View {
  const data = object(value);
  if (data.conversation_id !== conversationId || !Array.isArray(data.delivered) || !Array.isArray(data.attempts)) throw new Error('Invalid response');
  if (data.blocked === true) {
    if (data.delivered.length || data.attempts.length) throw new Error('Invalid closed Conversation');
    return { blocked: true, delivered: [], attempts: [], hasOlder: false };
  }
  if ('blocked' in data) throw new Error('Invalid closed state');
  return { hasOlder: data.delivered.length > pageSize, delivered: data.delivered.slice(-pageSize).map(value => {
    const item = object(value);
    if (typeof item.message_id !== 'string' || !item.message_id || typeof item.sender_id !== 'string' || !item.sender_id || typeof item.text !== 'string'
        || typeof item.delivered_at !== 'string' || !Number.isFinite(Date.parse(item.delivered_at))) throw new Error('Invalid response');
    return { message_id: item.message_id, sender_id: item.sender_id, text: item.text, delivered_at: item.delivered_at };
  }), attempts: data.attempts.map(value => receipt(value, conversationId)) };
}

export function ConversationPanel({ owner, conversationId, onUnauthorized }: { owner: string; conversationId: string; onUnauthorized: () => void }) {
  const [view, setView] = useState<View | null>(null);
  const [text, setText] = useState('');
  const [confirmingBlock, setConfirmingBlock] = useState(false);
  const [blocking, setBlocking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState<{ message_id: string; text: string } | null>(null);
  const operation = useRef<AbortController | null>(null);
  const history = useRef<HTMLDivElement>(null);
  const [historyNotice, setHistoryNotice] = useState('');
  const scrollToOldest = useRef(false);
  const revealRecent = useRef(false);
  const unresolved = useRef<{ text: string; key: string } | null>(null);
  const conversationPath = `/api/conversations/${encodeURIComponent(conversationId)}`;
  const path = conversationPath + '/messages';

  const storageKey = draftKey(owner, conversationId);
  const updateDraft = useCallback((value: string) => {
    setText(value);
    if (owner) writeDraft(storageKey, value);
  }, [storageKey, owner]);

  const closeView = useCallback(() => {
    operation.current?.abort();
    setView({ blocked: true, delivered: [], attempts: [], hasOlder: false });
    updateDraft(''); setRetry(null); setConfirmingBlock(false); unresolved.current = null;
    setError(''); setHistoryNotice(''); setBusy(false); setBlocking(false);
  }, [updateDraft]);

  const begin = () => {
    operation.current?.abort();
    setHistoryNotice('');
    const controller = new AbortController();
    operation.current = controller;
    return controller;
  };
  const load = useCallback(async (before?: string, announceRecent = false) => {
    const controller = new AbortController();
    operation.current?.abort(); operation.current = controller;
    setBusy(true); setError(''); setHistoryNotice('');
    try {
      const query = new URLSearchParams({ limit: String(pageSize + 1) });
      if (before) query.set('before', before);
      const response = await fetch(path + '?' + query, { credentials: 'same-origin', signal: controller.signal });
      if (controller.signal.aborted) return;
      if (response.status === 401) { onUnauthorized(); return; }
      if (!response.ok) throw new Error('Unavailable');
      const data = conversation(await response.json(), conversationId);
      if (!controller.signal.aborted) {
        scrollToOldest.current = Boolean(before);
        revealRecent.current = announceRecent;
        setView(previous => before && previous && !data.blocked
          ? { ...data, delivered: [...data.delivered, ...previous.delivered] } : data);
        if (!data.blocked && before) {
          const count = data.delivered.length;
          setHistoryNotice(count === 0 ? 'No older Messages.' : count === 1 ? 'Loaded 1 older Message.' : `Loaded ${count} older Messages.`);
        } else if (!data.blocked && announceRecent) {
          setHistoryNotice('Showing the most recent Messages.');
        }
        if (data.blocked) {
          updateDraft(''); setRetry(null); setConfirmingBlock(false); unresolved.current = null;
        }
      }
    } catch { if (!controller.signal.aborted) setError('Could not refresh the Conversation. Loaded Messages may be out of date; please retry.'); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }, [conversationId, path, onUnauthorized, updateDraft]);
  useEffect(() => {
    setView(null); setRetry(null); setText(owner ? readDraft(storageKey) : ''); setConfirmingBlock(false); setBlocking(false); unresolved.current = null;
    void load();
    return () => operation.current?.abort();
  }, [load, storageKey, owner]);
  useLayoutEffect(() => {
    const log = history.current;
    if (!log) return;
    log.scrollTop = scrollToOldest.current ? 0 : log.scrollHeight;
    if (scrollToOldest.current) {
      log.firstElementChild?.scrollIntoView({ block: 'nearest' });
      scrollToOldest.current = false;
    } else if (revealRecent.current) {
      log.lastElementChild?.scrollIntoView({ block: 'nearest' });
      revealRecent.current = false;
    }
  }, [view?.delivered]);

  function remember(item: Receipt) {
    setView(previous => ({ delivered: previous?.delivered || [], hasOlder: previous?.hasOlder ?? false,
      attempts: [...(previous?.attempts || []).filter(old => old.message_id !== item.message_id), item] }));
  }

  async function send(body: string) {
    const controller = begin();
    setBusy(true); setError('');
    const key = unresolved.current?.text === body ? unresolved.current.key : crypto.randomUUID();
    unresolved.current = { text: body, key };
    try {
      const response = await fetch(path, { method: 'POST', credentials: 'same-origin', signal: controller.signal,
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ request_id: key, text: body }) });
      if (controller.signal.aborted) return;
      if (response.status === 401) { onUnauthorized(); return; }
      if (response.status === 409) {
        const failure = object(await response.json());
        if (controller.signal.aborted) return;
        if (failure.reason === 'conversation_closed') { closeView(); return; }
      }
      if (!response.ok) { setError(response.status === 409 ? 'This request or Message text already has a decision. Refresh or change your Message.'
        : 'Could not send. Your text is still here; review it and retry.'); return; }
      const item = receipt(await response.json(), conversationId);
      if (controller.signal.aborted) return;
      unresolved.current = null; remember(item);
      if (item.retry_allowed) setRetry({ message_id: item.message_id, text: body });
      else { updateDraft(''); setRetry(null); }
      await load();
    } catch { if (!controller.signal.aborted) setError('Could not confirm your Message. Retry to check the same request.'); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }

  async function submit(messageId: string) {
    const controller = begin(); setBusy(true); setError('');
    try {
      const response = await fetch(`/api/messages/${encodeURIComponent(messageId)}/review`, {
        method: 'POST', credentials: 'same-origin', signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      if (response.status === 401) { onUnauthorized(); return; }
      if (response.status === 409) {
        const failure = object(await response.json());
        if (controller.signal.aborted) return;
        if (failure.reason === 'conversation_closed') { closeView(); return; }
      }
      if (!response.ok) throw new Error('Unavailable');
      const item = receipt(await response.json(), conversationId);
      if (controller.signal.aborted) return;
      remember(item);
      if (retry?.message_id === messageId && text === retry.text) updateDraft('');
      setRetry(current => current?.message_id === messageId ? null : current);
      await load();
    } catch { if (!controller.signal.aborted) setError('Could not submit for review. Refresh and retry.'); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }

  async function block() {
    if (blocking) return;
    const controller = begin(); setBlocking(true); setBusy(true); setError('');
    try {
      const response = await fetch(conversationPath + '/block', {
        method: 'POST', credentials: 'same-origin', signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      if (response.status === 401) { onUnauthorized(); return; }
      if (!response.ok) throw new Error('Block refused');
      const result = object(await response.json());
      if (controller.signal.aborted) return;
      if (result.conversation_id !== conversationId || result.blocked !== true) throw new Error('Invalid Block response');
      closeView();
    } catch {
      if (!controller.signal.aborted) setError('Could not confirm the Block. Refresh the Conversation and try again.');
    } finally { if (!controller.signal.aborted) { setBusy(false); setBlocking(false); } }
  }

  function compose(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); void send(text);
  }

  return <section className="member-conversation" aria-labelledby="conversation-heading">
    <header className="member-panel-heading">
      <h1 id="conversation-heading">Conversation</h1>
      {view && !view.blocked && <a className="member-quiet" href="#member-reveal">View Reveal</a>}
    </header>
    <p>Messages are checked before delivery. Demo only — use fictional details.</p>
    <button disabled={busy} onClick={() => void load()}>Refresh Conversation</button>
    <p className="timeline-notice" role="status">{view?.blocked ? 'This Conversation is closed.' : busy ? 'Checking…' : historyNotice}</p>
    {error && <p role="alert">{error}</p>}
    {view && !view.blocked && <>
      {confirmingBlock ? <div aria-label="Confirm ending this Conversation">
        <p>Blocking ends this Conversation and prevents another Match with this Member.</p>
        <button disabled={blocking} onClick={() => void block()}>Confirm Block</button>
        <button disabled={blocking} onClick={() => setConfirmingBlock(false)}>Cancel Block</button>
      </div> : <button disabled={blocking} onClick={() => setConfirmingBlock(true)}>Block Conversation</button>}
      {view.delivered.length > 0 && <nav className="timeline-controls" aria-label="Message history">
        {view.hasOlder && <button disabled={busy} onClick={() => void load(view.delivered[0].message_id)}>Load older Messages</button>}
        <button disabled={busy} onClick={() => void load(undefined, true)}>Jump to recent</button>
      </nav>}
      <div role="log" aria-label="Delivered Messages" className="delivery-timeline" ref={history} tabIndex={0} aria-live="off">
        {view.delivered.length === 0 && <p>No delivered Messages yet.</p>}
        {view.delivered.map((item, index, messages) => {
          const deliveredAt = new Date(item.delivered_at);
          const day = dayLabel.format(deliveredAt);
          const beginsDay = index === 0 || day !== dayLabel.format(new Date(messages[index - 1].delivered_at));
          const mine = item.sender_id === owner;
          return <div className="timeline-entry" key={item.message_id}>
            {beginsDay && <h3 className="timeline-date">{day}</h3>}
            <article className={'delivery-bubble' + (mine ? ' from-self' : '')} aria-label={mine ? 'Your Message' : 'Partner’s Message'}>
              <p className="message-body">{item.text}</p>
              <time dateTime={item.delivered_at}>{timeLabel.format(deliveredAt)}</time>
            </article>
          </div>;
        })}
      </div>
      <form onSubmit={compose}>
        <label htmlFor="message-text">Message</label>
        <textarea id="message-text" value={text} disabled={busy} onChange={event => updateDraft(event.target.value)} />
        <p>Up to 2,000 characters after normalization. No silent truncation.</p>
        <button disabled={busy} type="submit">Send Message</button>
      </form>
      <ul aria-label="Your Message status">
        {view.attempts.map((item, index) => <li key={item.message_id}>
          <p>Message attempt {index + 1}</p>
          <p>{item.review_state === 'pending' ? 'Under review. Not delivered.'
            : item.review_state === 'discarded' ? 'An Admin discarded this Message. Not delivered.'
            : item.outcome === 'Withheld' ? (item.retry_allowed
              ? item.can_submit_for_review ? 'Withheld — technical failure. Retry or submit for review.' : 'Withheld — technical failure. Retry is available.'
              : 'Withheld. Retry and review submission are unavailable.')
            : item.outcome === 'Escalated' ? 'Delivered and queued for Admin review.' : 'Delivered.'}</p>
          {item.can_submit_for_review && <button disabled={busy} onClick={() => void submit(item.message_id)}>Submit for review</button>}
          {item.retry_allowed && retry?.message_id === item.message_id && <button disabled={busy} onClick={() => void send(retry.text)}>Retry Message</button>}
        </li>)}
      </ul>
      <RevealPanel conversationId={conversationId} onUnauthorized={onUnauthorized} onClosed={closeView} />
    </>}
  </section>;
}
