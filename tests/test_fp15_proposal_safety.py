"""Member and Admin safety actions on a proposal before a Conversation exists."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier

from fastapi.testclient import TestClient
from test_t10_http import client_for, review_explanation
from test_t7_http import login
from vaeil.adapters.persistence import open_repository

pytest_plugins = ["test_repository_contract"]


def test_member_can_report_unreviewed_proposal_for_admin_review(repository_url):
    with open_repository(repository_url) as repo, client_for(repo) as client:
        with repo.transaction() as unit:
            unit.store_conversation(replace(unit.get_conversation("ab"), revealed=True))
            unit.commit()

        login(client, "admin")
        assert client.post("/api/admin/matches", json={}).json() == {"created": 1}
        login(client, "a")
        proposal, = client.get("/api/me/matches").json()["matches"]
        match_id = proposal["match_id"]
        assert proposal["state"] == "pending" and "conversation_id" not in proposal
        path = f"/api/me/matches/{match_id}/reports"
        login(client, "b")
        assert client.post(path, json={"reason": "scam"}).status_code == 404
        login(client, "a")
        receipt = client.post(path, json={"reason": "scam"})
        assert receipt.status_code == 201
        assert client.get("/api/admin/reports").status_code == 403

        login(client, "admin")
        row, = client.get("/api/admin/reports").json()["reports"]
        assert row["report_id"] == receipt.json()["report_id"]
        assert row["match_id"] == match_id
        assert row["reason"] == "scam" and row["status"] == "pending"
        reviewed = client.post(f"/api/admin/reports/{row['report_id']}/decision", json={"decision": "approve"})
        assert reviewed.status_code == 204
        assert client.get("/api/admin/reports").json() == {"reports": []}


def test_block_racing_first_acceptance_prevents_conversation_and_future_proposals(repository_url):
    with open_repository(repository_url) as repo, client_for(repo) as left:
        with repo.transaction() as unit:
            unit.store_conversation(replace(unit.get_conversation("ab"), revealed=True))
            unit.commit()
        login(left, "admin")
        assert left.post("/api/admin/matches", json={}).json() == {"created": 1}
        login(left, "a")
        proposal, = left.get("/api/me/matches").json()["matches"]
        path = f"/api/me/matches/{proposal['match_id']}"
        with TestClient(left.app, base_url="https://testserver", headers={"Origin": "https://testserver"}) as right:
            login(right, "b")
            assert right.post(path + "/block", json={}).status_code == 404
            login(right, "c")
            review_explanation(right, proposal["match_id"])
            start = Barrier(2, timeout=5)

            def accept():
                start.wait()
                return right.post(path + "/decision", json={"decision": "accept"})

            with ThreadPoolExecutor(max_workers=1) as pool:
                competing = pool.submit(accept)
                start.wait()
                blocked = left.post(path + "/block", json={})
                accepted = competing.result(timeout=10)
            assert blocked.status_code == 200
            assert accepted.status_code in (200, 409)
            if accepted.status_code == 200:
                assert "conversation_id" not in accepted.json()
            assert left.post(path + "/block", json={}).json() == blocked.json()
            assert left.post(path + "/decision", json={"decision": "accept"}).status_code == 409
            assert right.post(path + "/decision", json={"decision": "accept"}).status_code == 409
            assert left.get("/api/me/matches").json() == {"matches": []}
            assert right.get("/api/me/matches").json() == {"matches": []}
        login(left, "admin")
        assert left.post("/api/admin/matches", json={}).json() == {"created": 1}
        login(left, "a")
        assert left.get("/api/me/matches").json() == {"matches": []}
        login(left, "c")
        alternative, = left.get("/api/me/matches").json()["matches"]
        assert alternative["match_id"] != proposal["match_id"]
        assert alternative["partner"]["pseudonym"] == "Orbit"


def test_stale_pending_sheet_can_block_after_final_acceptance_commits(repository_url):
    with open_repository(repository_url) as repo, client_for(repo) as left:
        with repo.transaction() as unit:
            unit.store_conversation(replace(unit.get_conversation("ab"), revealed=True))
            unit.commit()
        login(left, "admin")
        assert left.post("/api/admin/matches", json={}).json() == {"created": 1}
        login(left, "a")
        proposal, = left.get("/api/me/matches").json()["matches"]
        path = f"/api/me/matches/{proposal['match_id']}"
        review_explanation(left, proposal["match_id"])
        assert left.post(path + "/decision", json={"decision": "accept"}).status_code == 200
        with TestClient(left.app, base_url="https://testserver", headers={"Origin": "https://testserver"}) as right:
            login(right, "c")
            review_explanation(right, proposal["match_id"])
            accepted = right.post(path + "/decision", json={"decision": "accept"}).json()
            assert left.post(path + "/block", json={}).status_code == 200
            assert right.get("/api/me/matches").json() == {"matches": []}
            closed = right.get(f"/api/conversations/{accepted['conversation_id']}/messages").json()
            assert closed["blocked"] is True
            assert closed["delivered"] == []
