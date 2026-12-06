import { useEffect, useState } from 'react';
import { ConversationPanel } from './ConversationPanel';
import { MatchPanel } from './MatchPanel';
import { InterviewPanel } from './InterviewPanel';
import { ProfileForm } from './ProfileForm';
import { PhotoCollection } from './PhotoCollection';
import './member.css';

const prompts = [
  ['What feels like home?', 'Think of a small ritual you’d love to share with someone. What makes it yours?'],
  ['A Sunday well spent', 'Picture an unhurried day together. Which part would you most look forward to?'],
  ['Feeling understood', 'Think of a time someone really listened. What did they do that stayed with you?'],
] as const;

type Destination = 'home' | 'matches' | 'profile';

function destination(): Destination {
  if (window.location.hash === '#matches') return 'matches';
  if (window.location.hash === '#profile') return 'profile';
  return 'home';
}

export function MemberApp({ principalId, onSessionExpired, onSignOut, busy, error }: {
  principalId: string; onSessionExpired: () => void; onSignOut: () => void; busy: boolean; error: string;
}) {
  const [view, setView] = useState(destination);
  const [profileVisited, setProfileVisited] = useState(view === 'profile');
  const [promptIndex, setPromptIndex] = useState(0);
  const [title, description] = prompts[promptIndex];
  const conversationId = new URLSearchParams(window.location.search).get('conversation');
  useEffect(() => {
    const navigate = () => {
      const next = destination();
      if (next === 'profile') setProfileVisited(true);
      setView(next);
    };
    window.addEventListener('hashchange', navigate);
    return () => window.removeEventListener('hashchange', navigate);
  }, []);
  function open(next: Destination) {
    const hash = '#' + next;
    if (conversationId) window.location.assign('/' + hash);
    else window.location.hash = hash;
  }
  return <main className="member-app" aria-label="Vaeil">
    <header className="member-bar">
      <button className="member-avatar" aria-label="Your profile" onClick={() => open('profile')}>
        Profile
      </button>
      <nav aria-label="Member navigation">
        <button aria-pressed={!conversationId && view === 'home'} onClick={() => open('home')}>
          Home
        </button>
        <button aria-pressed={!conversationId && view === 'matches'} onClick={() => open('matches')}>
          Matches
        </button>
      </nav>
      <button className="member-signout" aria-label="Sign out" title="Sign out" onClick={onSignOut} disabled={busy}>
        Sign out
      </button>
    </header>
    {error && <p role="alert">{error}</p>}
    {profileVisited && !conversationId && <div className="member-profile" hidden={view !== 'profile'}>
        <p>Your membership is approved.</p>
        <ProfileForm onSessionExpired={onSessionExpired} />
        <PhotoCollection key={principalId} onSessionExpired={onSessionExpired} />
        {view === 'profile' && <InterviewPanel onSessionExpired={onSessionExpired} />}
      </div>}
    {conversationId ? <ConversationPanel owner={principalId} conversationId={conversationId} onUnauthorized={onSessionExpired} />
      : <div className="member-viewport" hidden={view === 'profile'}>
        <div className={'member-track ' + (view === 'matches' ? 'show-matches' : '')}>
          <div className="member-home" inert={view !== 'home'}>
            <div className="member-hero">
              <div className="member-hero-copy">
                <h1>Member Home</h1>
                <p className="member-headline">Make room for a good conversation.</p>
                <p>Meet through shared values, at a pace that feels right for both of you.</p>
                <button className="member-action" onClick={() => open('matches')}>See your Matches <span aria-hidden="true">↗</span></button>
              </div>
              <div className="member-art" aria-hidden="true">
                <span className="member-art-ring" />
                <span className="member-art-ring member-art-ring-cross" />
                <span className="member-art-core" />
              </div>
            </div>
            <div className="member-prompt">
              <div aria-live="polite"><h2>{title}</h2><p>{description}</p></div>
              <button onClick={() => setPromptIndex(current => (current + 1) % prompts.length)}>Another prompt</button>
              <button onClick={() => open('profile')}>Explore my values <span aria-hidden="true">↗</span></button>
            </div>
          </div>
          <div className="member-matches" inert={view !== 'matches'}>
            <MatchPanel active={view === 'matches'} onSessionExpired={onSessionExpired} />
          </div>
        </div>
      </div>}
    <footer className="member-footer"><a href="/demo">Explore the fictional walkthrough</a></footer>
  </main>;
}
