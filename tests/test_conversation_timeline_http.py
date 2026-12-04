"""Audience and ordering of paginated delivered Conversation history."""
from datetime import timedelta

from test_t7_application import REQUEST, REQUEST2
from test_t7_http import login
from test_t11_http import client_for
from vaeil.adapters.persistence import open_repository

pytest_plugins = ["test_repository_contract"]


def test_latest_page_and_older_page_respect_delivery_order_and_block(repository_url):
    messages = "/api/conversations/ab/messages"
    with open_repository(repository_url) as repo:
        client, _, clock = client_for(repo)
        with client:
            login(client, "a")
            for key, text in [(REQUEST, "First delivery."), (REQUEST2, "Most recent delivery.")]:
                sent = client.post(messages, json={"request_id": key, "text": text})
                assert sent.status_code == 202
                clock.moment += timedelta(days=1)
            login(client, "b")
            latest = client.get(messages, params={"limit": 1})
            assert latest.status_code == 200
            page = latest.json()
            assert [row["text"] for row in page["delivered"]] == ["Most recent delivery."]
            assert page["attempts"] == []
            older = {"limit": 1, "before": page["delivered"][0]["message_id"]}
            previous = client.get(messages, params=older)
            assert previous.status_code == 200
            assert [row["text"] for row in previous.json()["delivered"]] == ["First delivery."]
            assert client.post("/api/conversations/ab/block").status_code == 200
            for participant in ("b", "a"):
                login(client, participant)
                closed = client.get(messages, params=older)
                assert closed.status_code == 200
                assert closed.json() == {"conversation_id": "ab", "blocked": True, "delivered": [], "attempts": []}
