"""Authenticated explanation review and independent Match decisions."""
from dataclasses import replace

from test_t10_http import client_for, review_explanation
from test_t7_http import login
from vaeil.adapters.persistence import open_repository
from vaeil.domain.matching import MatchDecision
from vaeil.domain.profile import CoreValue

pytest_plugins = ["test_repository_contract"]


def test_opening_explanation_does_not_unlock_decision_until_acknowledged(repository_url):
    with open_repository(repository_url) as repo, client_for(repo) as client:
        with repo.transaction() as unit:
            unit.store_conversation(replace(unit.get_conversation("ab"), revealed=True))
            unit.commit()
        login(client, "admin")
        assert client.post("/api/admin/matches", json={}).json() == {"created": 1}
        login(client, "a")
        match, = client.get("/api/me/matches").json()["matches"]
        path = "/api/me/matches/" + match["match_id"]
        for choice in ("accept", "decline"):
            assert client.post(path + "/decision", json={"decision": choice}).json() == {
                "reason": "explanation_review_required"
            }
        assert client.post(path + "/explanation/acknowledge", json={"version": "0" * 64}).status_code == 409
        login(client, "b")
        assert client.post(path + "/explanation", json={}).status_code == 404
        login(client, "a")
        opened = client.post(path + "/explanation", json={})
        assert opened.status_code == 200
        assert set(opened.json()) == {"text", "acknowledged", "version"}
        assert opened.json()["text"] and opened.json()["acknowledged"] is False
        assert client.post(path + "/decision", json={"decision": "accept"}).status_code == 409
        confirmation = {"version": opened.json()["version"]}
        assert client.post(path + "/explanation/acknowledge", json=confirmation).status_code == 204
        assert client.post(path + "/explanation/acknowledge", json=confirmation).status_code == 204
        first = client.post(path + "/decision", json={"decision": "accept"}).json()
        assert first["state"] == "pending" and "conversation_id" not in first
        login(client, "c")
        other_review = client.post(path + "/explanation", json={}).json()
        assert other_review["acknowledged"] is False
        assert client.post(path + "/decision", json={"decision": "accept"}).status_code == 409
        assert client.post(path + "/explanation/acknowledge", json={"version": other_review["version"]}).status_code == 204
        final = client.post(path + "/decision", json={"decision": "accept"}).json()
        assert final["state"] == "accepted" and final["conversation_id"]
        assert client.post(path + "/decision", json={"decision": "accept"}).json() == final


def test_existing_acceptance_survives_rollout_but_outstanding_decision_requires_review(repository_url):
    with open_repository(repository_url) as repo, client_for(repo) as client:
        with repo.transaction() as unit:
            unit.store_conversation(replace(unit.get_conversation("ab"), revealed=True))
            unit.commit()
        login(client, "admin")
        assert client.post("/api/admin/matches", json={}).json() == {"created": 1}
        login(client, "a")
        proposal, = client.get("/api/me/matches").json()["matches"]
        match_id = proposal["match_id"]
        with repo.transaction() as unit:
            original = unit.get_match(match_id)
            unit.update_match(original.record_decision("a", MatchDecision.ACCEPT))
            unit.commit()
        decision_url = f"/api/me/matches/{match_id}/decision"
        retry = client.post(decision_url, json={"decision": "accept"})
        assert retry.status_code == 200 and retry.json()["decision"] == "accept"
        assert client.post(decision_url, json={"decision": "decline"}).status_code == 409
        login(client, "c")
        denied = client.post(decision_url, json={"decision": "decline"})
        assert denied.status_code == 409 and denied.json() == {"reason": "explanation_review_required"}


def test_profile_change_requires_review_of_updated_explanation(repository_url):
    with open_repository(repository_url) as repo, client_for(repo) as client:
        with repo.transaction() as unit:
            unit.store_conversation(replace(unit.get_conversation("ab"), revealed=True))
            unit.commit()
        login(client, "admin")
        assert client.post("/api/admin/matches", json={}).json() == {"created": 1}
        login(client, "a")
        proposal, = client.get("/api/me/matches").json()["matches"]
        path = f"/api/me/matches/{proposal['match_id']}"
        review_explanation(client, proposal["match_id"])
        old = client.post(path + "/explanation", json={}).json()
        assert "honesty" in old["text"]
        with repo.transaction() as unit:
            profile = unit.get_member("c").values_profile
            unit.update_values_profile("c", replace(profile, values=frozenset({CoreValue.CREATIVITY})))
            unit.commit()
        assert client.post(path + "/explanation/acknowledge", json={"version": old["version"]}).status_code == 409
        assert client.post(path + "/decision", json={"decision": "accept"}).status_code == 409
        updated = client.post(path + "/explanation", json={}).json()
        assert updated["acknowledged"] is False and "honesty" not in updated["text"]
        assert updated["version"] != old["version"]
        assert client.post(path + "/explanation/acknowledge", json={"version": old["version"]}).status_code == 409
        assert client.post(path + "/decision", json={"decision": "accept"}).status_code == 409
        assert client.post(path + "/explanation/acknowledge", json={"version": updated["version"]}).status_code == 204
        assert client.post(path + "/decision", json={"decision": "accept"}).status_code == 200
