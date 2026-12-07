import { useEffect, useRef, useState } from 'react';

const formats = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus'];
const voicePath = '/api/me/interview/voice/';

export function InterviewVoice({ provider, consentValue, fallbackPrompt, onUseText, onSessionExpired }: {
  provider: string;
  consentValue: string;
  fallbackPrompt?: string;
  onUseText: (text: string) => void;
  onSessionExpired: () => void;
}) {
  const [consent, setConsent] = useState(false);
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [clip, setClip] = useState<Blob | null>(null);
  const [transcript, setTranscript] = useState('');
  const [promptUrl, setPromptUrl] = useState('');
  const [offerDeviceVoice, setOfferDeviceVoice] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const deviceSpeech = useRef<SpeechSynthesisUtterance | null>(null);
  const [error, setError] = useState('');
  const scope = useRef<AbortController | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const mimeType = typeof MediaRecorder === 'undefined' ? undefined : formats.find(type => MediaRecorder.isTypeSupported(type));

  useEffect(() => {
    const controller = new AbortController();
    scope.current = controller;
    return () => {
      controller.abort();
      if (deviceSpeech.current) window.speechSynthesis.cancel();
      window.clearTimeout(timer.current);
      if (recorder.current?.state === 'recording') recorder.current.stop();
      recorder.current?.stream.getTracks().forEach(track => track.stop());
    };
  }, []);

  useEffect(() => () => { if (promptUrl) URL.revokeObjectURL(promptUrl); }, [promptUrl]);

  async function start() {
    const signal = scope.current?.signal;
    if (!signal || signal.aborted || !consent || !mimeType) return;
    setBusy(true);
    setError('');
    setClip(null);
    setTranscript('');
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
      if (signal.aborted) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      const capture = new MediaRecorder(stream, { mimeType });
      recorder.current = capture;
      const parts: Blob[] = [];
      capture.ondataavailable = event => { if (event.data.size) parts.push(event.data); };
      capture.onstop = () => {
        window.clearTimeout(timer.current);
        capture.stream.getTracks().forEach(track => track.stop());
        recorder.current = null;
        if (signal.aborted) return;
        setRecording(false);
        if (parts.length) setClip(new Blob(parts, { type: mimeType }));
      };
      capture.start();
      setRecording(true);
      timer.current = window.setTimeout(() => { if (capture.state === 'recording') capture.stop(); }, 30000);
    } catch {
      stream?.getTracks().forEach(track => track.stop());
      recorder.current = null;
      if (!signal.aborted) setError('Microphone access is unavailable. You can type your answer.');
    } finally {
      if (!signal.aborted) setBusy(false);
    }
  }

  function playOnDevice() {
    const synth = window.speechSynthesis;
    const voice = synth?.getVoices().find(candidate => candidate.localService && /^en(?:-|$)/i.test(candidate.lang));
    if (!voice || !fallbackPrompt || typeof window.SpeechSynthesisUtterance !== 'function') {
      setError('An English device voice is unavailable. You can read the prompt below.');
      return;
    }
    setError('');
    setSpeaking(true);
    const utterance = new SpeechSynthesisUtterance(fallbackPrompt);
    utterance.voice = voice;
    utterance.lang = voice.lang;
    deviceSpeech.current = utterance;
    const done = () => {
      if (deviceSpeech.current !== utterance) return;
      deviceSpeech.current = null;
      if (!scope.current?.signal.aborted) setSpeaking(false);
    };
    utterance.onend = done;
    utterance.onerror = () => {
      done();
      if (!scope.current?.signal.aborted) setError('Device playback failed. You can read the prompt below.');
    };
    synth.speak(utterance);
  }

  async function request(kind: 'prompt' | 'transcribe') {
    const signal = scope.current?.signal;
    if (!signal || signal.aborted || (kind === 'transcribe' && (!consent || !clip))) return;
    setBusy(true);
    setError('');
    if (kind === 'prompt') setOfferDeviceVoice(false);
    try {
      const response = await fetch(voicePath + kind, {
        method: 'POST', signal, cache: 'no-store',
        ...(kind === 'transcribe' && clip ? {
          body: clip, headers: { 'Content-Type': clip.type, 'X-Vaeil-Voice-Consent': consentValue },
        } : {}),
      });
      if (signal.aborted) return;
      if (response.status === 401) { onSessionExpired(); return; }
      if (!response.ok) throw new Error('Voice unavailable');
      if (kind === 'prompt') {
        const audio = await response.blob();
        if (!signal.aborted) setPromptUrl(URL.createObjectURL(audio));
      } else {
        const { transcript: text } = await response.json();
        if (signal.aborted) return;
        if (typeof text !== 'string' || !text.trim()) {
          setError('No speech was recognized. Try another recording or type your answer.');
          return;
        }
        setTranscript(text);
      }
    } catch {
      if (!signal.aborted) {
        if (kind === 'prompt' && fallbackPrompt) {
          setOfferDeviceVoice(true);
          setError('Cloud playback is unavailable. Try your device voice.');
        } else {
          setError('Voice is unavailable. You can continue by typing.');
        }
      }
    } finally {
      if (!signal.aborted) {
        if (kind === 'transcribe') setClip(null);
        setBusy(false);
      }
    }
  }

  return <fieldset>
    <legend>Voice interview practice</legend>
    <button type="button" disabled={busy || recording || speaking} onClick={() => void request('prompt')}>Hear interview prompt</button>
    {offerDeviceVoice && <button type="button" disabled={recording || speaking}
      onClick={playOnDevice}>Play with device voice</button>}
    {speaking && <p role="status">Playing interview prompt…</p>}
    {promptUrl && <audio key={promptUrl} src={promptUrl} controls autoPlay aria-label="Spoken interview prompt" />}
    {mimeType && typeof navigator.mediaDevices?.getUserMedia === 'function' ? <>
      <label className="profile-choice"><input type="checkbox" checked={consent} disabled={recording || busy}
        onChange={event => { setConsent(event.target.checked); if (!event.target.checked) setClip(null); }} />
        Send my selected recording to {provider} for transcription
      </label>
      <p>Practice with fictional details. Record up to 30 seconds, then choose whether to transcribe it.</p>
      {recording
        ? <button type="button" onClick={() => {
          if (recorder.current?.state === 'recording') recorder.current.stop();
        }}>Stop recording</button>
        : <button type="button" disabled={busy || !consent || speaking} onClick={() => void start()}>Start recording</button>}
      {clip && <div>
        <button type="button" disabled={busy} onClick={() => void request('transcribe')}>Transcribe recording</button>
        <button type="button" disabled={busy} onClick={() => setClip(null)}>Discard recording</button>
      </div>}
    </> : <p>Voice recording is unavailable in this browser. You can type your answer.</p>}
    {transcript && <div>
      <p aria-live="polite">{transcript}</p>
      <button type="button" onClick={() => { onUseText(transcript); setTranscript(''); }}>Use transcription</button>
    </div>}
    {busy && <p role="status">Preparing voice…</p>}
    {error && <p role="alert">{error}</p>}
  </fieldset>;
}
