import { useEffect } from 'react';
import { ConversationPanel } from './ConversationPanel';
import { MatchPanel } from './MatchPanel';
import { ProfileForm } from './ProfileForm';
import './member.css';

type MemberAppProps = {
  busy: boolean;
  error: string;
  onSignOut: () => void;
  onSessionExpired: () => void;
};

export function MemberApp({ busy, error, onSignOut, onSessionExpired }: MemberAppProps) {
  const conversationId = new URLSearchParams(window.location.search).get('conversation');
  useEffect(() => {
    const anchor = window.location.hash;
    if (anchor === '#member-home' || anchor === '#member-matches' || anchor === '#member-profile') {
      document.getElementById(anchor.slice(1))?.focus();
    }
  }, []);

  return <main className="member-app" aria-label="Vaeil">
    <header className="member-bar">
      <a className="member-wordmark" href="/#member-home" aria-label="Vaeil home">Vaeil</a>
      <nav aria-label="Member navigation">
        <a href="/#member-home">Home</a>
        <a href="/#member-matches">Matches</a>
        <a href="/#member-profile">Profile</a>
      </nav>
      <button className="member-quiet" onClick={onSignOut} disabled={busy}>Sign out</button>
    </header>
    {error && <p role="alert">{error}</p>}
    {conversationId
      ? <ConversationPanel key={conversationId} conversationId={conversationId} onUnauthorized={onSessionExpired} />
      : <>
        <div className="member-hero" id="member-home" tabIndex={-1}>
          <div className="member-hero-copy">
            <h1>Member Home</h1>
            <p className="member-headline">Make room for a good conversation.</p>
            <p>Meet through shared values, at a pace that feels right for both of you.</p>
            <a className="member-action" href="#member-matches">Explore Matches <span aria-hidden="true">↗</span></a>
          </div>
          <div className="member-art" aria-hidden="true">
            <span className="member-art-ring" />
            <span className="member-art-ring member-art-ring-cross" />
            <span className="member-art-core" />
          </div>
        </div>
        <MatchPanel onSessionExpired={onSessionExpired} />
        <div className="member-profile" id="member-profile" tabIndex={-1}>
          <p>Your membership is approved.</p>
          <ProfileForm onSessionExpired={onSessionExpired} />
        </div>
      </>}
    <footer><a href="/demo">Explore the fictional walkthrough</a></footer>
  </main>;
}
