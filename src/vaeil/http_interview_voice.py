"""Same-origin, Member-only access to the optional voice interview controls."""

from hashlib import sha256
from importlib.resources import files

from fastapi import Depends, Request, Response
from starlette.concurrency import run_in_threadpool

from vaeil.domain.interview import SpeechUnavailable, spoken_interview_prompt

MAX_AUDIO_BYTES = 1024 * 1024
AUDIO_FORMATS = {
    "audio/webm": ("WEBM_OPUS", b"\x1a\x45\xdf\xa3"),
    "audio/ogg": ("OGG_OPUS", b"OggS"),
}


def attach_interview_voice_routes(app, provider, *, speech, actor, check_origin, safe_response):
    @app.post("/api/me/interview/voice/prompt", dependencies=[Depends(check_origin)])
    def voice_prompt(principal=Depends(actor), application=Depends(provider)):
        interview = application.own_interview(actor=principal)
        prompt = spoken_interview_prompt(len(interview["transcript"]))
        media_type = speech.audio_type
        source = "cloud"
        try:
            audio = speech.synthesize(prompt)
        except SpeechUnavailable:
            filename = sha256(prompt.encode()).hexdigest()[:16] + ".mp3"
            recording = files("vaeil").joinpath("interview_prompts", filename)
            try:
                audio = recording.read_bytes()
            except OSError:
                return safe_response({"reason": "speech_unavailable"}, 503)
            media_type = "audio/mpeg"
            source = "bundled"
        return Response(audio, media_type=media_type, headers={
            "Cache-Control": "no-store",
            "X-Vaeil-Prompt-Source": source,
        })

    @app.post("/api/me/interview/voice/transcribe", dependencies=[Depends(check_origin)])
    async def transcribe(request: Request, principal=Depends(actor), application=Depends(provider)):
        await run_in_threadpool(application.own_interview, actor=principal)
        if request.headers.get("x-vaeil-voice-consent") != speech.consent:
            return safe_response({"reason": "voice_consent_required"}, 400)
        media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if media_type not in AUDIO_FORMATS:
            return safe_response({"reason": "unsupported_audio"}, 415)
        encoding, header = AUDIO_FORMATS[media_type]
        audio = bytearray()
        async for chunk in request.stream():
            if len(audio) + len(chunk) > MAX_AUDIO_BYTES:
                return safe_response({"reason": "audio_too_large"}, 413)
            audio.extend(chunk)
        if not audio.startswith(header):
            return safe_response({"reason": "invalid_audio"}, 400)
        try:
            text = await run_in_threadpool(speech.transcribe, bytes(audio), encoding)
        except SpeechUnavailable:
            return safe_response({"reason": "speech_unavailable"}, 503)
        return safe_response({"transcript": text})
