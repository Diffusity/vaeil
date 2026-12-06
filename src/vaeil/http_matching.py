"""Explicit same-origin Match payloads and authenticated actions."""
from fastapi import Body, Depends, HTTPException, Response

from vaeil.domain.matching import ExplanationReviewRequiredError, MatchConflictError, MatchDecision, MatchNotFoundError
from vaeil.domain.member import serialize_member_view


def match_payload(view):
    payload = dict(match_id=view.match_id, state=view.state,
                   decision=None if view.decision is None else view.decision.value,
                   partner=serialize_member_view(view.partner))
    if view.conversation_id is not None:
        payload["conversation_id"] = view.conversation_id
    if view.profile_summary is not None:
        payload["profile_summary"] = view.profile_summary
    return payload


def attach_matching_routes(app, provider, *, actor, check_origin, exact, safe_response):
    @app.exception_handler(MatchNotFoundError)
    async def not_found(request, error):
        return safe_response({"reason": "not_found"}, 404)

    @app.exception_handler(MatchConflictError)
    async def conflict(request, error):
        return safe_response({"reason": "match_conflict"}, 409)

    @app.exception_handler(ExplanationReviewRequiredError)
    async def review_required(request, error):
        return safe_response({"reason": "explanation_review_required"}, 409)

    @app.post("/api/admin/matches", dependencies=[Depends(check_origin)])
    def propose(body: dict = Body(default={}), principal=Depends(actor), matching=Depends(provider)):
        exact(body, set())
        return safe_response({"created": matching.propose_matches(actor=principal)})

    @app.get("/api/me/matches")
    def matches(principal=Depends(actor), matching=Depends(provider)):
        return safe_response({"matches": [match_payload(view) for view in matching.read_matches(actor=principal)]})

    @app.get("/api/me/preferences")
    def preferences(principal=Depends(actor), matching=Depends(provider)):
        return safe_response({"dating_cities": list(matching.dating_cities(actor=principal))})

    @app.put("/api/me/preferences", dependencies=[Depends(check_origin)])
    def save_preferences(body: dict = Body(...), principal=Depends(actor), matching=Depends(provider)):
        exact(body, {"dating_cities"})
        cities = body["dating_cities"]
        if not isinstance(cities, list) or any(
            not isinstance(city, str) or not city.strip() or not city.isprintable() for city in cities
        ):
            raise HTTPException(400, detail="Invalid dating cities.")
        normalized = tuple(dict.fromkeys(city.strip() for city in cities))
        matching.save_dating_cities(actor=principal, cities=normalized)
        return safe_response({"dating_cities": list(normalized)})

    @app.post("/api/me/matches/{match_id}/explanation", dependencies=[Depends(check_origin)])
    def explanation(match_id: str, body: dict = Body(default={}), principal=Depends(actor), matching=Depends(provider)):
        exact(body, set())
        text, acknowledged, version = matching.match_explanation(actor=principal, match_id=match_id)
        return safe_response({"text": text, "acknowledged": acknowledged, "version": version})

    @app.post("/api/me/matches/{match_id}/explanation/acknowledge", dependencies=[Depends(check_origin)])
    def acknowledge(match_id: str, body: dict = Body(default={}), principal=Depends(actor), matching=Depends(provider)):
        exact(body, {"version"})
        version = body["version"]
        if not isinstance(version, str) or len(version) != 64:
            raise HTTPException(400, detail="Invalid explanation version.")
        matching.match_explanation(actor=principal, match_id=match_id, version=version)
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    @app.post("/api/me/matches/{match_id}/decision", dependencies=[Depends(check_origin)])
    def decide(match_id: str, body: dict = Body(...), principal=Depends(actor), matching=Depends(provider)):
        exact(body, {"decision"})
        try:
            decision = MatchDecision(body["decision"])
        except (TypeError, ValueError):
            raise HTTPException(400, detail="Invalid Match decision.") from None
        return safe_response(match_payload(matching.decide_match(actor=principal, match_id=match_id, decision=decision)))
