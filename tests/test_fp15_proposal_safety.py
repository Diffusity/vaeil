"""Member and Admin safety actions on a proposal before a Conversation exists."""

from dataclasses import replace

from test_t10_http import client_for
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
