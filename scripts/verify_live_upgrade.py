"""One-time upgrade check using disposable PostgreSQL and fictional data."""
import os
import sys

from fastapi.testclient import TestClient
from test_t6_application import app_for
from test_t7_application import setup
from test_t7_http import login
from vaeil.adapters.persistence import open_repository
from vaeil.domain.matching import Match
from vaeil.web import create_app


def verify_legacy(repository):
    setup(repository)
    with repository.transaction() as unit:
        unit.create_match(Match("legacy-ac", ("a", "c")))
        unit.commit()


def verify_upgrade(repository):
    app = create_app(admission_application=app_for(repository))
    with TestClient(app, base_url="https://testserver", headers={"Origin": "https://testserver"}) as client:
        login(client, "a")
        assert client.get("/api/me/photos").json() == {"photos": [], "primary_photo_id": None}
        assert client.get("/api/me/profile-summary").json() == {"draft": None, "approved": None}
        assert client.get("/api/conversations/ab/messages").status_code == 200
        match, = client.get("/api/me/matches").json()["matches"]
        assert match["match_id"] == "legacy-ac"
        login(client, "admin")
        assert client.post("/api/admin/matches", json={}).json() == {"created": 0}


if __name__ == "__main__":
    with open_repository(os.environ["DATABASE_URL"]) as repo:
        {"legacy": verify_legacy, "upgraded": verify_upgrade}[sys.argv[1]](repo)
