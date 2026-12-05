import { useCallback, useEffect, useRef, useState } from 'react';
import { singleChoices } from './ProfileForm';

type Choice = 'accept' | 'decline';
type MatchAction = { decision: Choice } | { reason: string } | { version: string } | Record<string, never>;
type Match = {
  match_id: string; state: 'pending' | 'accepted' | 'declined'; decision: Choice | null;
  partner: { pseudonym: string; values_profile: Record<string, string | string[]> };
  conversation_id?: string;
  profile_summary?: string;
};

function object(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function readMatch(value: unknown): Match {
  if (!object(value) || typeof value.match_id !== 'string'
      || (value.state !== 'pending' && value.state !== 'accepted' && value.state !== 'declined')
      || (value.decision !== null && value.decision !== 'accept' && value.decision !== 'decline')
      || !object(value.partner) || Object.keys(value.partner).length !== 2
      || typeof value.partner.pseudonym !== 'string' || !object(value.partner.values_profile)) throw new Error('Invalid Match');
  if (value.state === 'accepted'
    ? typeof value.conversation_id !== 'string' || !value.conversation_id || value.decision !== 'accept'
    : 'conversation_id' in value) throw new Error('Invalid Conversation link');
  const profile = value.partner.values_profile;
  const clean: Match['partner']['values_profile'] = {};
  for (const [key, field] of Object.entries(singleChoices)) {
    const option = field.options.find(([code]) => code === profile[key]);
    if (!option) throw new Error('Invalid Values Profile');
    clean[field.label] = option[1];
  }
  for (const [key, label] of [['interests', 'Interests'], ['values', 'Values']]) {
    const list = profile[key];
    if (!Array.isArray(list) || !list.length || list.some(item => typeof item !== 'string')) throw new Error('Invalid list');
    clean[label] = list;
  }
  if (typeof profile.about !== 'string') throw new Error('Invalid About');
  if ('profile_summary' in value && typeof value.profile_summary !== 'string') throw new Error('Invalid summary');
  clean.About = profile.about;
  return { match_id: value.match_id, state: value.state, decision: value.decision,
    partner: { pseudonym: value.partner.pseudonym, values_profile: clean },
    ...(typeof value.profile_summary === 'string' ? { profile_summary: value.profile_summary } : {}),
    ...(typeof value.conversation_id === 'string' ? { conversation_id: value.conversation_id } : {}) };
}

export function MatchPanel({ active, onSessionExpired }: { active: boolean; onSessionExpired: () => void }) {
  const [matches, setMatches] = useState<Match[] | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [explanation, setExplanation] = useState<{ text: string; acknowledged: boolean; version: string } | null>(null);
  const [safetyAction, setSafetyAction] = useState<'report' | 'block' | null>(null);
  const [reason, setReason] = useState('');
  const [reported, setReported] = useState<ReadonlySet<string>>(new Set());
  const sheet = useRef<HTMLDialogElement>(null);
  const selected = matches?.find(match => match.match_id === selectedId);
  const scope = useRef<AbortController | null>(null);
  const locked = useRef(false);

  const run = useCallback(async (path: string, action?: MatchAction) => {
    const signal = scope.current?.signal;
    if (!signal || signal.aborted || locked.current) return;
    locked.current = true;
    setBusy(true); setError('');
    try {
      const response = await fetch(path, { credentials: 'same-origin', signal,
        ...(action === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(action) }) });
      if (signal.aborted) return;
      if (response.status === 401 || response.status === 403) { onSessionExpired(); return; }
      if (action && response.status === 409) {
        const conflict: unknown = await response.json();
        if (signal.aborted) return;
        if (object(conflict) && conflict.reason === 'report_conflict') {
          setError('This proposal is closed or already reported. Refresh Matches for its current status.');
          return;
        }
        if (object(conflict) && conflict.reason === 'explanation_review_required') {
          setExplanation(null);
          setError('Open and review the current Match explanation before deciding.');
          return;
        }
      }
      if (!response.ok) throw new Error('Match request refused');
      if (path.endsWith('/explanation/acknowledge')) {
        if (response.status !== 204) throw new Error('Invalid acknowledgment');
        setExplanation(current => current && { ...current, acknowledged: true });
        return;
      }
      const payload: unknown = await response.json();
      if (signal.aborted) return;
      if (action === undefined) {
        if (!object(payload) || !Array.isArray(payload.matches)) throw new Error('Invalid Matches');
        setMatches(payload.matches.map(readMatch));
      } else if (path.endsWith('/explanation')) {
        if (!object(payload) || typeof payload.text !== 'string' || typeof payload.acknowledged !== 'boolean'
            || typeof payload.version !== 'string')
          throw new Error('Invalid explanation');
        setExplanation({ text: payload.text, acknowledged: payload.acknowledged, version: payload.version });
      } else if ('decision' in action) {
        const changed = readMatch(payload);
        const expected = path.split('/').at(-2);
        if (encodeURIComponent(changed.match_id) !== expected || changed.decision !== action.decision) throw new Error('Invalid decision response');
        setMatches(current => current?.map(item => item.match_id === changed.match_id ? changed : item) ?? null);
        if (sheet.current?.dataset.matchId === changed.match_id) sheet.current.close();
      } else if ('reason' in action) {
        if (!object(payload) || typeof payload.report_id !== 'string') throw new Error('Invalid Report receipt');
        const matchId = decodeURIComponent(path.split('/').at(-2) ?? '');
        setReported(current => new Set([...current, matchId]));
        setSafetyAction(null);
      } else {
        if (!object(payload) || payload.blocked !== true || typeof payload.match_id !== 'string'
            || encodeURIComponent(payload.match_id) !== path.split('/').at(-2)) throw new Error('Invalid Block receipt');
        setMatches(current => current?.filter(item => item.match_id !== payload.match_id) ?? null);
        sheet.current?.close();
      }
    } catch {
      if (!signal.aborted) setError('Could not confirm the Match request. Refresh Matches and try again.');
    } finally {
      if (!signal.aborted) { locked.current = false; setBusy(false); }
    }
  }, [onSessionExpired]);

  useEffect(() => {
    if (!active) {
      sheet.current?.close();
      setSelectedId(null);
      return;
    }
    setMatches(null);
    const controller = new AbortController();
    scope.current = controller; locked.current = false;
    void run('/api/me/matches');
    return () => { controller.abort(); scope.current = null; };
  }, [active, run]);

  return <section aria-labelledby="match-heading">
    <h3 id="match-heading">Matches</h3>
    <button disabled={busy} onClick={() => void run('/api/me/matches')}>Refresh Matches</button>
    {busy && <p role="status">Checking Matches…</p>}
    {error && <p role="alert">{error}</p>}
    {matches?.length === 0 && <p>No Matches yet.</p>}
    {!!matches?.length && <ul>{matches.map(item => <li key={item.match_id}>
      <h4><button className="match-row" aria-disabled={busy} aria-label={'View Match with ' + item.partner.pseudonym}
        onClick={() => {
          if (busy) return;
          setSafetyAction(null);
          setReason('');
          setError('');
          setExplanation(null);
          setSelectedId(item.match_id);
          sheet.current?.showModal();
        }}><span>{item.partner.pseudonym}</span><span aria-hidden="true">›</span></button></h4>
      {item.state === 'declined' && <p>Match declined.</p>}
      {item.state === 'pending' && <p>{item.decision ? 'Waiting for the other Member.' : 'Ready to review'}</p>}
      {item.state === 'accepted' && item.conversation_id &&
        <a href={'/?conversation=' + encodeURIComponent(item.conversation_id)}>Open Conversation</a>}
    </li>)}</ul>}
    <dialog className="match-sheet" ref={sheet} aria-labelledby="sheet-pseudonym" data-match-id={selectedId}
      onClick={event => {
        if (event.target === event.currentTarget) event.currentTarget.close();
      }}>
      <div className="match-sheet-body">
        <header>
          <div><p>Values Profile</p><h2 id="sheet-pseudonym">{selected?.partner.pseudonym}</h2></div>
          <button className="sheet-close" aria-label="Close Match details" autoFocus onClick={() => sheet.current?.close()}>×</button>
        </header>
        {selected && <>
          {selected.profile_summary && <><h3>Profile Summary</h3><p>{selected.profile_summary}</p></>}
          {selected.state === 'pending' && <div className="match-safety">
            {reported.has(selected.match_id) && <p role="status">Report sent.</p>}
            {safetyAction === null && <>
              {!reported.has(selected.match_id) && <button disabled={busy} onClick={() => setSafetyAction('report')}>Report Match</button>}
              <button disabled={busy} onClick={() => setSafetyAction('block')}>Block Match</button>
            </>}
            {safetyAction === 'report' && <form onSubmit={event => {
              event.preventDefault();
              void run('/api/me/matches/' + encodeURIComponent(selected.match_id) + '/reports', { reason });
            }}>
              <label>Report reason<select required value={reason} onChange={event => setReason(event.target.value)}>
                <option value="">Choose a reason</option>
                <option value="harassment">Harassment</option>
                <option value="identity_pressure">Pressure to share identity</option>
                <option value="scam">Scam</option>
                <option value="other">Other</option>
              </select></label>
              <div className="sheet-actions">
                <button type="button" disabled={busy} onClick={() => setSafetyAction(null)}>Cancel</button>
                <button type="submit" disabled={busy || !reason}>Send Report</button>
              </div>
            </form>}
            {safetyAction === 'block' && <>
              <p>This closes the Match and prevents future proposals between you.</p>
              <div className="sheet-actions">
                <button disabled={busy} onClick={() => setSafetyAction(null)}>Cancel</button>
                <button disabled={busy} onClick={() =>
                  void run('/api/me/matches/' + encodeURIComponent(selected.match_id) + '/block', {})}>Confirm Block</button>
              </div>
            </>}
          </div>}
          <dl>{Object.entries(selected.partner.values_profile).filter(([, value]) => value.length > 0).map(([label, value]) =>
            <div key={label}><dt>{label}</dt><dd>{Array.isArray(value) ? value.join(', ') : value}</dd></div>)}</dl>
          {error && <p role="alert">{error}</p>}
          {selected.state === 'pending' && !selected.decision && safetyAction === null && <div className="match-explanation">
            {explanation ? <>
              <p>{explanation.text}</p>
              {explanation.acknowledged ? <p>Explanation reviewed.</p> :
                <button disabled={busy} onClick={() => void run(
                  '/api/me/matches/' + encodeURIComponent(selected.match_id) + '/explanation/acknowledge',
                  { version: explanation.version }
                )}>I’ve reviewed this</button>}
            </> : <button disabled={busy} onClick={() => void run(
              '/api/me/matches/' + encodeURIComponent(selected.match_id) + '/explanation', {}
            )}>Read Match explanation</button>}
          </div>}
          {selected.state === 'pending' && !selected.decision && safetyAction === null && <div className="sheet-actions">
            {(['decline', 'accept'] as const).map(choice => <button key={choice} disabled={busy || !explanation?.acknowledged} onClick={() =>
              void run('/api/me/matches/' + encodeURIComponent(selected.match_id) + '/decision', { decision: choice })}>
              {choice === 'accept' ? 'Accept Match' : 'Decline Match'}
            </button>)}
          </div>}
        </>}
      </div>
    </dialog>
  </section>;
}
