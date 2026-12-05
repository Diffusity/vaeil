"""Private interview behavior through the authenticated Member API."""
from test_t10_http import client_for
from test_t7_http import login
from vaeil.adapters.persistence import open_repository

pytest_plugins = ["test_repository_contract"]


def test_member_resumes_their_own_interview_after_signing_in_again(repository_url):
    answer = "Gardening with my sister gives me time to listen."
    path = "/api/me/interview"
    with open_repository(repository_url) as repo, client_for(repo) as client:
        login(client, "a")
        initial = client.get(path)
        assert initial.status_code == 200
        first_question = initial.json()["question"]
        submitted = client.post(path + "/answers", json={"answer": answer, "expected_turn": 0})
        assert submitted.status_code == 200
        next_question = submitted.json()["question"]
        assert next_question != first_question
        assert "garden" in next_question.lower() or "sister" in next_question.lower()
        retry = client.post(path + "/answers", json={"answer": answer, "expected_turn": 0})
        assert retry.json() == submitted.json()
        stale = client.post(path + "/answers", json={"answer": "Another answer.", "expected_turn": 0})
        assert stale.status_code == 409
        assert client.delete("/api/session").status_code == 204
        login(client, "b")
        assert answer not in client.get(path).text
        login(client, "a")
        resumed = client.get(path)
        assert resumed.headers["cache-control"] == "no-store"
        assert resumed.json()["question"] == next_question
        assert resumed.json()["transcript"] == [{"question": first_question, "answer": answer}]


def test_owner_can_erase_and_restart_only_their_own_transcript(repository_url):
    path = "/api/me/interview"
    old = {"answer": "My private memory of the garden.", "expected_turn": 0}
    with open_repository(repository_url) as repo, client_for(repo) as client:
        login(client, "a")
        first_question = client.get(path).json()["question"]
        assert client.post(path + "/answers", json=old).status_code == 200
        login(client, "b")
        assert old["answer"] not in client.get(path).text
        other = client.post(path + "/answers", json={"answer": "My knitting circle.", "expected_turn": 0}).json()
        login(client, "a")
        assert client.delete(path, headers={"Origin": "https://wrong.invalid"}).status_code == 403
        assert old["answer"] in client.get(path).text
        erased = client.delete(path)
        assert erased.status_code == 200
        clean = erased.json()
        assert clean["question"] == first_question and clean["transcript"] == []
        assert old["answer"] not in erased.text
        assert client.post(path + "/answers", json=old).status_code == 409
        assert client.delete("/api/session").status_code == 204
        login(client, "b")
        assert client.get(path).json() == other
        login(client, "a")
        assert client.get(path).json() == clean
        fresh = client.post(path + "/answers", json={
            "answer": "A new start.", "expected_turn": 0, "generation": clean["generation"],
        })
        assert fresh.status_code == 200
        assert fresh.json()["transcript"] == [{"question": first_question, "answer": "A new start."}]
        assert client.delete(path).status_code == 409
        assert client.get(path).json() == fresh.json()
