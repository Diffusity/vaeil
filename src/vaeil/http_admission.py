"""Explicit authenticated HTTP payloads; submitted roles and private error echoes are refused."""
from datetime import date
import os
from fastapi import Body, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from vaeil.application.admission import ApplicationSubmission, DraftReceipt
from vaeil.domain import MemberIdentity, serialize_member_view
from vaeil.domain import InvalidInviteError, InviteAlreadyRedeemedError, UnderageError, FutureDateOfBirthError
from vaeil.domain import InvalidPseudonymError, PseudonymAlreadySetError, PseudonymTakenError
from vaeil.domain.admission import ApplicationNoteError
from vaeil.domain.authentication import AuthenticationError, AccessDeniedError, AdmissionConflictError, AdmissionDecision
from vaeil.domain.profile import InvalidValuesProfileError, ProfileDraftInput, profile_draft_payload
from vaeil.domain.repository import RepositoryError, ApplicationConflictError, InviteConflictError
from vaeil.adapters.authentication import PasswordPolicyError, PasswordBusyError

from vaeil.domain.interview import FICTIONAL_COACHING_EXAMPLE, SpeechUnavailable, spoken_interview_prompt
from vaeil.domain.summary import UnsafeSummaryError

COOKIE = "vaeil_session"


def attach_admission_routes(app, provider, *, message_provider=None, reveal_provider=None, matching_provider=None,
                            safety_provider=None, interview_speech=None, interview_coaching=None):
    def safe_response(payload, status=200):
        return JSONResponse(payload, status_code=status, headers={"Cache-Control": "no-store"})

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, error):
        return safe_response({"reason": "invalid_request"}, 400)

    errors = {
        UnsafeSummaryError: (400, "unsafe_summary"),
        AuthenticationError: (401, "invalid_credentials"), AccessDeniedError: (403, "access_denied"),
        InvalidInviteError: (400, "invalid_invite"), InviteAlreadyRedeemedError: (409, "invite_used"),
        UnderageError: (400, "age_gate"), FutureDateOfBirthError: (400, "age_gate"),
        ApplicationNoteError: (400, "invalid_note"), InvalidValuesProfileError: (400, "invalid_profile"),
        InvalidPseudonymError: (400, "invalid_pseudonym"), PseudonymAlreadySetError: (409, "pseudonym_fixed"),
        PseudonymTakenError: (409, "pseudonym_taken"), AdmissionConflictError: (409, "admission_conflict"),
        ApplicationConflictError: (409, "application_conflict"), InviteConflictError: (409, "invite_conflict"),
        RepositoryError: (503, "unavailable"), PasswordBusyError: (503, "busy"), PasswordPolicyError: (400, "password_policy"),
    }
    for error_type, (status, reason) in errors.items():
        async def handle(request, error, _status=status, _reason=reason):
            payload = {"reason": _reason}
            if isinstance(error, InvalidValuesProfileError):
                payload.update(can_rephrase=error.can_rephrase, message=error.message, field=error.field)
            elif isinstance(error, ApplicationNoteError):
                payload.update(can_rephrase=True, message="Remove contact details or rephrase your application note.")
            return safe_response(payload, _status)
        app.add_exception_handler(error_type, handle)

    def check_origin(request: Request):
        expected = str(request.base_url).rstrip("/")
        if request.headers.get("origin") != expected or request.headers.get("sec-fetch-site") == "cross-site":
            raise AccessDeniedError("Access is not permitted.")

    def actor(request: Request, application=Depends(provider)):
        return application.session(request.cookies.get(COOKIE, ""))

    def exact(body, required, optional=()):
        try:
            for value in body.values():
                if isinstance(value, str):
                    value.encode("utf-8")
        except UnicodeError:
            raise HTTPException(400, detail="Invalid request.") from None
        if set(body) - set(required) - set(optional) or set(required) - set(body):
            raise HTTPException(400, detail="Invalid request.")

    def principal_payload(principal):
        return dict(principal_id=principal.principal_id, role=principal.role.value, admission=principal.admission.value)

    def own_payload(view):
        if isinstance(view, DraftReceipt):
            return dict(complete=False, values_profile=profile_draft_payload(view.values_profile))
        return serialize_member_view(view)

    @app.post("/api/applications", dependencies=[Depends(check_origin)])
    def apply(body: dict = Body(...), application=Depends(provider)):
        exact(body, {"legal_name", "email", "date_of_birth", "invite_code", "password", "application_note"}, {"phone"})
        try:
            identity = MemberIdentity(application.tokens.new_id(), body["legal_name"], body["email"],
                                      body.get("phone"), date.fromisoformat(body["date_of_birth"]))
            command = ApplicationSubmission(identity, body["invite_code"], body["application_note"],
                                            application.passwords.hash_password(body["password"]))
        except (ValueError, TypeError):
            raise HTTPException(400, detail="Invalid request.") from None
        receipt = application.apply(command)
        return safe_response(dict(applicant_id=receipt.applicant_id, admission=receipt.admission.value), 202)

    @app.post("/api/sessions", dependencies=[Depends(check_origin)])
    def login(request: Request, body: dict = Body(...), application=Depends(provider)):
        exact(body, {"email", "password"})
        grant = application.login(body["email"], body["password"])
        response = safe_response(principal_payload(grant.principal))
        response.set_cookie(COOKIE, grant.token, max_age=86400, httponly=True, samesite="lax", path="/",
                            secure=request.url.scheme == "https" or os.environ.get("VAEIL_SECURE_COOKIES") == "1")
        return response

    @app.get("/api/session")
    def session(principal=Depends(actor)):
        return safe_response(principal_payload(principal))

    @app.delete("/api/session", dependencies=[Depends(check_origin)])
    def logout(request: Request, application=Depends(provider)):
        application.logout(request.cookies.get(COOKIE, ""))
        response = Response(status_code=204, headers={"Cache-Control": "no-store"})
        response.delete_cookie(COOKIE, path="/", httponly=True, samesite="lax",
                               secure=request.url.scheme == "https" or os.environ.get("VAEIL_SECURE_COOKIES") == "1")
        return response

    @app.get("/api/me/interview")
    def interview(principal=Depends(actor), application=Depends(provider)):
        view = application.own_interview(actor=principal)
        if interview_speech is not None:
            view["voice_available"] = True
            view["voice_provider"] = interview_speech.provider
            view["voice_consent"] = interview_speech.consent
            view["spoken_prompt"] = spoken_interview_prompt(len(view["transcript"]))
        if interview_coaching is not None:
            view["coaching_example"] = FICTIONAL_COACHING_EXAMPLE
        return safe_response(view)

    if interview_speech is not None:
        from vaeil.http_interview_voice import attach_interview_voice_routes
        attach_interview_voice_routes(app, provider, speech=interview_speech, actor=actor,
                                      check_origin=check_origin, safe_response=safe_response)

    if interview_coaching is not None:
        @app.post("/api/me/interview/coaching/example", dependencies=[Depends(check_origin)])
        def coach_example(principal=Depends(actor), application=Depends(provider)):
            application.own_interview(actor=principal)
            try:
                return safe_response({"suggestion": interview_coaching.coach_fictional_example()})
            except SpeechUnavailable:
                return safe_response({"reason": "coaching_unavailable"}, 503)

    def interview_generation(body):
        generation = body.get("generation", 0)
        if type(generation) is not int or generation < 0:
            raise HTTPException(400, detail="Invalid interview generation.")
        return generation

    @app.delete("/api/me/interview", dependencies=[Depends(check_origin)])
    def delete_transcript(body: dict = Body(default={}), principal=Depends(actor), application=Depends(provider)):
        exact(body, set(), {"generation"})
        return safe_response(application.delete_own_transcript(actor=principal, generation=interview_generation(body)))

    @app.post("/api/me/interview/answers", dependencies=[Depends(check_origin)])
    def answer_interview(body: dict = Body(...), principal=Depends(actor), application=Depends(provider)):
        exact(body, {"answer"}, {"expected_turn", "generation"})
        answer = body["answer"]
        expected = body.get("expected_turn")
        if not isinstance(answer, str) or not 1 <= len(answer.strip()) <= 2000:
            raise HTTPException(400, detail="Invalid answer.")
        if expected is not None and (type(expected) is not int or expected < 0):
            raise HTTPException(400, detail="Invalid turn.")
        return safe_response(application.answer_interview(
            actor=principal, answer=answer.strip(), expected_turn=expected, generation=interview_generation(body)))

    @app.get("/api/me/profile-summary")
    def summaries(principal=Depends(actor), application=Depends(provider)):
        return safe_response(application.own_summaries(actor=principal))

    @app.post("/api/me/profile-summary/draft", dependencies=[Depends(check_origin)])
    def draft_summary(body: dict = Body(...), principal=Depends(actor), application=Depends(provider)):
        exact(body, {"base_version", "generation"}, {"answer", "correct_turn"})
        base = body["base_version"]
        if base is not None and not isinstance(base, str):
            raise HTTPException(400, detail="Invalid base version.")
        answer = body.get("answer")
        if "answer" in body and (not isinstance(answer, str) or not 1 <= len(answer.strip()) <= 2000):
            raise HTTPException(400, detail="Invalid correction answer.")
        turn = body.get("correct_turn")
        if "correct_turn" in body and (type(turn) is not int or turn < 0 or answer is None):
            raise HTTPException(400, detail="Invalid correction target.")
        return safe_response(application.generate_summary(actor=principal, generation=interview_generation(body),
                             base_version=base, answer=answer.strip() if answer else None, correct_turn=turn))

    @app.post("/api/me/profile-summary/approve", dependencies=[Depends(check_origin)])
    def approve_summary(body: dict = Body(...), principal=Depends(actor), application=Depends(provider)):
        exact(body, {"version"})
        if not isinstance(body["version"], str) or not body["version"]:
            raise HTTPException(400, detail="Invalid version.")
        return safe_response(application.approve_summary(actor=principal, version=body["version"]))

    @app.get("/api/me/profile")
    def profile(principal=Depends(actor), application=Depends(provider)):
        return safe_response(own_payload(application.own_profile(actor=principal)))

    @app.put("/api/me/profile", dependencies=[Depends(check_origin)])
    def save_profile(body: dict = Body(...), principal=Depends(actor), application=Depends(provider)):
        exact(body, set(), {"pseudonym", "relationship_intent", "life_stage", "interests", "values",
                            "communication_style", "pace_and_lifestyle", "about"})
        try:
            draft = ProfileDraftInput(**body)
        except TypeError:
            raise HTTPException(400, detail="Invalid request.") from None
        return safe_response(own_payload(application.save_own_profile(actor=principal, draft=draft)))

    @app.post("/api/admin/invites", dependencies=[Depends(check_origin)])
    def issue_invite(body: dict = Body(default={}), principal=Depends(actor), application=Depends(provider)):
        exact(body, set())
        issued = application.issue_invite(actor=principal)
        return safe_response({"invite_code": issued.invite_code}, 201)

    @app.get("/api/admin/applications")
    def applications(principal=Depends(actor), application=Depends(provider)):
        pending = application.pending_applications(actor=principal)
        return safe_response({"applications": [dict(applicant_id=item.principal.identity.member_id,
                                                     application_note=item.note) for item in pending]})

    @app.post("/api/admin/applications/{applicant_id}/decision", dependencies=[Depends(check_origin)])
    def decide(applicant_id: str, body: dict = Body(...), principal=Depends(actor), application=Depends(provider)):
        exact(body, {"decision"})
        try:
            decision = AdmissionDecision(body["decision"])
        except (ValueError, TypeError):
            raise HTTPException(400, detail="Invalid decision.") from None
        application.decide_admission(actor=principal, applicant_id=applicant_id, decision=decision)
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    from vaeil.http_photos import attach_photo_routes
    attach_photo_routes(app, provider, actor=actor, check_origin=check_origin, safe_response=safe_response)

    if message_provider is not None:
        from vaeil.http_messaging import attach_message_routes
        attach_message_routes(app, message_provider, actor=actor, check_origin=check_origin, exact=exact, safe_response=safe_response)

    if reveal_provider is not None:
        from vaeil.http_reveal import attach_reveal_routes
        attach_reveal_routes(app, reveal_provider, actor=actor, check_origin=check_origin, exact=exact, safe_response=safe_response)

    if matching_provider is not None:
        from vaeil.http_matching import attach_matching_routes
        attach_matching_routes(app, matching_provider, actor=actor, check_origin=check_origin,
                               exact=exact, safe_response=safe_response)

    if safety_provider is not None:
        from vaeil.http_safety import attach_safety_routes
        attach_safety_routes(app, safety_provider, actor=actor, check_origin=check_origin,
                             exact=exact, safe_response=safe_response)
