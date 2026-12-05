import { useEffect, useState } from 'react';
import { ConversationPanel } from './ConversationPanel';
import { MatchPanel } from './MatchPanel';
import { InterviewPanel } from './InterviewPanel';
import { ProfileForm } from './ProfileForm';
import { PhotoCollection } from './PhotoCollection';
import avatar from './assets/member/avatar.png';
import banner from './assets/member/banner.gif';
import stillBanner from './assets/member/banner.png';
import cocktail from './assets/member/cocktail.png';
import homeOrb from './assets/member/home-orb.gif';
import stillOrb from './assets/member/home-orb.png';
import homeIcon from './assets/member/wave-dot.png';
import matchesIcon from './assets/member/intro-icon.png';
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
        <img src={avatar} alt="" />
      </button>
      <nav aria-label="Member navigation">
        <button aria-pressed={!conversationId && view === 'home'} onClick={() => open('home')}>
          <img src={homeIcon} alt="" />Home
        </button>
        <button aria-pressed={!conversationId && view === 'matches'} onClick={() => open('matches')}>
          <img src={matchesIcon} alt="" />Matches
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
            <button className="member-banner" onClick={() => open('matches')}>
              <picture><source media="(prefers-reduced-motion: reduce)" srcSet={stillBanner} /><img src={banner} alt="" /></picture>
              <span>See your Matches</span><span aria-hidden="true">→</span>
            </button>
            <div className="member-prompt">
              <img src={cocktail} alt="" />
              <div aria-live="polite"><h1>{title}</h1><p>{description}</p></div>
              <button onClick={() => open('profile')}>Explore my values <span aria-hidden="true">→</span></button>
            </div>
            <div className="member-orb">
              <picture><source media="(prefers-reduced-motion: reduce)" srcSet={stillOrb} /><img src={homeOrb} alt="" /></picture>
              <button onClick={() => setPromptIndex(current => (current + 1) % prompts.length)}>Another prompt</button>
            </div>
          </div>
          <div className="member-matches" inert={view !== 'matches'}>
            <MatchPanel active={view === 'matches'} onSessionExpired={onSessionExpired} />
          </div>
        </div>
      </div>}
  </main>;
}
