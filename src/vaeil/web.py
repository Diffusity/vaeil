"""Same-origin fictional demo and explicitly authorized admission APIs."""

from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import JSONResponse, FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from datetime import date
from pathlib import Path
from contextlib import asynccontextmanager
from vaeil.runtime import RuntimeAdmission
from vaeil.application.matching import MatchingApplication
from vaeil.application.safety import SafetyApplication
from vaeil.http_admission import attach_admission_routes
import os
from vaeil.adapters.readiness import check_database_ready

from vaeil.domain import (
    MemberIdentity, Member, Pseudonym, build_values_profile, RelationshipIntent,
    LifeStage, Interest, CoreValue, CommunicationStyle, PaceAndLifestyle,
    ConversationRevealState, project_member_for_viewer, serialize_member_view,
)

FRONTEND_DIST = Path(os.environ.get(
    "VAEIL_FRONTEND_DIR", str(Path(__file__).resolve().parents[2] / "frontend" / "dist"),
))


def demo_member() -> Member:
    """Only fictional fixtures, including unmistakable private-value canaries."""
    identity = MemberIdentity("demo-subject", "DemoPrivateNameZXQ", "demo-private-zxq@example.invalid",
                              "+919876543210", date(1987, 3, 14))
    profile = build_values_profile(
        owner=identity, relationship_intent=RelationshipIntent.LONG_TERM,
        life_stage=LifeStage.UNDERGRADUATE, interests=[Interest.READING],
        values=[CoreValue.HONESTY], communication_style=CommunicationStyle.DIRECT,
        pace_and_lifestyle=PaceAndLifestyle.QUIET_AND_ROUTINE,
    )
    return Member(identity, Pseudonym("Comet"), profile)


def create_app(*, admission_application=None, message_application=None, reveal_application=None,
               interview_speech=None, interview_coaching=None) -> FastAPI:
    runtime = RuntimeAdmission()
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if groq_key and os.environ.get("VAEIL_GROQ_INTERVIEW") == "1":
        from vaeil.adapters.groq_interview import GroqInterview
        groq = GroqInterview(groq_key)
        if interview_speech is None:
            interview_speech = groq
        if interview_coaching is None:
            interview_coaching = groq
    if interview_speech is None and os.environ.get("VAEIL_GOOGLE_SPEECH") == "1":
        from vaeil.adapters.google_speech import GoogleInterviewSpeech
        interview_speech = GoogleInterviewSpeech()

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            runtime.close()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

    def admission_provider():
        return admission_application if admission_application is not None else runtime.get()

    def message_provider():
        return message_application if message_application is not None else runtime.get_messages()

    def reveal_provider():
        return reveal_application if reveal_application is not None else runtime.get_reveal()

    def matching_provider(application=Depends(admission_provider)):
        return MatchingApplication(application.repository, tokens=application.tokens)

    def safety_provider(application=Depends(admission_provider)):
        return SafetyApplication(application.repository, tokens=application.tokens, clock=application.clock)

    attach_admission_routes(app, admission_provider, message_provider=message_provider,
                            reveal_provider=reveal_provider, matching_provider=matching_provider,
                            safety_provider=safety_provider, interview_speech=interview_speech,
                            interview_coaching=interview_coaching)
    member = demo_member()
    context = ConversationRevealState("demo-pair", ("demo-subject", "demo-viewer"), False)

    @app.get("/api/demo/member")
    def anonymous_member(request: Request):
        if request.query_params:
            raise HTTPException(400, "This fictional demo does not accept parameters.")
        view = project_member_for_viewer(member, viewer_id="demo-viewer", conversation=context)
        return JSONResponse(serialize_member_view(view), headers={"Cache-Control": "no-store"})

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/ready")
    async def ready(available: bool = Depends(check_database_ready)):
        return JSONResponse(
            {"status": "ready" if available else "unavailable"},
            status_code=200 if available else 503, headers={"Cache-Control": "no-store"},
        )

    @app.get("/")
    def index():
        index_file = FRONTEND_DIST / "index.html"
        if not index_file.is_file():
            return PlainTextResponse("Build the demo first: npm.cmd run build --prefix frontend", status_code=503)
        return FileResponse(index_file, headers={"Cache-Control": "no-store"})

    @app.get("/demo")
    def interactive_demo():
        walkthrough = FRONTEND_DIST / "demo.html"
        if not walkthrough.is_file():
            return PlainTextResponse("The interactive demo is unavailable.", status_code=503)
        return FileResponse(walkthrough, headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": (
                "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                "form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
            ),
        })

    assets = FRONTEND_DIST / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
    return app
