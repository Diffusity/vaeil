from dataclasses import replace

from test_t10_http import client_for, review_explanation, seed_matching_publication
from test_t7_http import login
from vaeil.adapters.persistence import open_repository
from vaeil.domain.matching import Match

pytest_plugins = ["test_repository_contract"]


def test_only_new_proposals_require_six_photos_and_approved_summary(repository_url):
    with open_repository(repository_url) as repo, client_for(repo, published=False) as client:
        with repo.transaction() as unit:
            unit.store_conversation(replace(unit.get_conversation("ab"), revealed=True))
            unit.create_match(Match("legacy", ("a", "b")))
            seed_matching_publication(unit, "c")
            for index in range(6):
                unit.add_private_photo("a", f"a-photo-{index}", "image/png", b"fixture")
            unit.replace_summary("a", "draft", {"version": "draft", "text": "Enjoys quiet walks."})
            unit.commit()

        login(client, "a")
        assert client.get("/api/conversations/ab/messages").status_code == 200
        legacy, = client.get("/api/me/matches").json()["matches"]
        assert legacy["match_id"] == "legacy"
        assert legacy["state"] == "pending"
        review_explanation(client, "legacy")
        decision = client.post("/api/me/matches/legacy/decision", json={"decision": "decline"})
        assert decision.status_code == 200 and decision.json()["state"] == "declined"
        login(client, "admin")
        assert client.post("/api/admin/matches", json={}).json() == {"created": 0}

        with repo.transaction() as unit:
            unit.remove_private_photo("a", "a-photo-5")
            unit.replace_summary("a", "approved", {"version": "approved", "text": "Enjoys quiet walks."})
            unit.commit()
        assert client.post("/api/admin/matches", json={}).json() == {"created": 0}
        with repo.transaction() as unit:
            unit.add_private_photo("a", "a-photo-6", "image/png", b"fixture")
            unit.commit()
        assert client.post("/api/admin/matches", json={}).json() == {"created": 1}

        login(client, "a")
        pending, = [row for row in client.get("/api/me/matches").json()["matches"] if row["state"] == "pending"]
        assert pending["partner"]["pseudonym"] == "Star"
