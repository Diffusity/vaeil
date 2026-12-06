from dataclasses import replace

from test_t10_http import client_for, review_explanation
from test_t7_http import login
from vaeil.adapters.persistence import open_repository
from vaeil.domain.matching import Match

pytest_plugins = ["test_repository_contract"]


def test_only_the_approved_summary_reaches_a_match(repository_url):
    path = "/api/me/profile-summary"
    with open_repository(repository_url) as repo, client_for(repo, published=False) as client:
        with repo.transaction() as unit:
            unit.store_conversation(replace(unit.get_conversation("ab"), revealed=True))
            unit.create_match(Match("legacy-summary", ("a", "c")))
            unit.commit()
        login(client, "a")
        answer = "I enjoy cooking noodles with friends. My private memory stays in the interview."
        assert client.post("/api/me/interview/answers", json={"answer": answer}).status_code == 200
        generated = client.post(path + "/draft", json={"generation": 0, "base_version": None})
        assert generated.status_code == 200
        first = generated.json()["draft"]
        assert "cooking" in first["text"].lower() and answer not in first["text"]
        login(client, "c")
        assert client.get(path).json() == {"draft": None, "approved": None}
        assert "profile_summary" not in client.get("/api/me/matches").json()["matches"][0]
        assert client.post(path + "/approve", json={"version": first["version"]}).status_code == 409
        login(client, "a")
        assert client.post(path + "/approve", json={"version": first["version"]}).json()["approved"] == first
        corrected = client.post(path + "/draft", json={
            "base_version": first["version"], "generation": 0, "answer": "I prefer pottery on the weekend.",
        }).json()["draft"]
        assert corrected != first and "pottery" in corrected["text"].lower()
        login(client, "c")
        visible = client.get("/api/me/matches")
        assert visible.json()["matches"][0]["profile_summary"] == first["text"]
        assert answer not in visible.text and "pottery" not in visible.text
        login(client, "a")
        assert client.post(path + "/approve", json={"version": corrected["version"]}).json()["approved"] == corrected
        login(client, "c")
        assert client.get("/api/me/matches").json()["matches"][0]["profile_summary"] == corrected["text"]


def test_rejected_drafts_and_transcript_erasure_preserve_only_already_approved_text(repository_url):
    path = "/api/me/profile-summary"
    interview = "/api/me/interview"
    initial = {"generation": 0, "base_version": None}
    with open_repository(repository_url) as repo, client_for(repo, published=False) as client:
        login(client, "a")
        assert client.post(path + "/draft", json=initial).status_code == 409
        private = "Reach me at owner@example.invalid"
        assert client.post(interview + "/answers", json={"answer": private}).status_code == 200
        rejected = client.post(path + "/draft", json=initial)
        assert rejected.status_code == 400 and private not in rejected.text
        assert client.get(path).json() == {"draft": None, "approved": None}
        first = client.post(path + "/draft", json={**initial, "answer": "I enjoy hiking."}).json()["draft"]
        assert client.post(path + "/approve", json={"version": first["version"], "text": private}).status_code == 400
        assert client.post(path + "/approve", json={"version": first["version"]}).status_code == 200
        revision = {"generation": 0, "base_version": first["version"], "answer": "I prefer running."}
        second = client.post(path + "/draft", json=revision).json()["draft"]
        assert client.post(path + "/draft", json=revision).status_code == 409
        assert client.delete(interview).status_code == 200
        assert client.get(path).json() == {"draft": None, "approved": first}
        assert client.post(path + "/approve", json={"version": second["version"]}).status_code == 409
        assert client.post(path + "/draft", json=revision).status_code == 409


def test_blocked_partner_cannot_read_later_summary_by_listing_or_replaying_accept(repository_url):
    with open_repository(repository_url) as repo, client_for(repo, published=False) as client:
        with repo.transaction() as unit:
            unit.store_conversation(replace(unit.get_conversation("ab"), revealed=True))
            unit.create_match(Match("legacy-block", ("a", "c")))
            unit.commit()
        for member in ("c", "a"):
            login(client, member)
            match, = client.get("/api/me/matches").json()["matches"]
            match_id = match["match_id"]
            review_explanation(client, match_id)
            decision = f"/api/me/matches/{match_id}/decision"
            accepted = client.post(decision, json={"decision": "accept"}).json()
        assert client.post(f"/api/conversations/{accepted['conversation_id']}/block").status_code == 200
        path = "/api/me/profile-summary"
        assert client.post("/api/me/interview/answers", json={"answer": "I enjoy drawing birds."}).status_code == 200
        draft = client.post(path + "/draft", json={"generation": 0, "base_version": None}).json()["draft"]
        assert client.post(path + "/approve", json={"version": draft["version"]}).status_code == 200
        login(client, "c")
        listed, = client.get("/api/me/matches").json()["matches"]
        replay = client.post(decision, json={"decision": "accept"})
        assert replay.status_code == 200
        for result in (listed, replay.json()):
            assert "profile_summary" not in result
            assert result["conversation_id"] == accepted["conversation_id"]


def test_correcting_one_answer_keeps_other_interview_topics_in_the_draft(repository_url):
    path = "/api/me/profile-summary"
    with open_repository(repository_url) as repo, client_for(repo, published=False) as client:
        login(client, "a")
        for answer in ["I enjoy pottery.", "I value patience.", "I like birdwatching."]:
            assert client.post("/api/me/interview/answers", json={"answer": answer}).status_code == 200
        draft = client.post(path + "/draft", json={"generation": 0, "base_version": None}).json()["draft"]
        assert all(topic in draft["text"] for topic in ["pottery", "patience", "birdwatching"])
        first = {"generation": 0, "base_version": draft["version"], "answer": "I value kindness.", "correct_turn": 1}
        corrected = client.post(path + "/draft", json=first).json()["draft"]
        assert all(topic in corrected["text"] for topic in ["pottery", "kindness", "birdwatching"])
        assert "patience" not in corrected["text"]
        next_change = {**first, "base_version": corrected["version"], "correct_turn": 0, "answer": "I enjoy cycling."}
        revised = client.post(path + "/draft", json=next_change).json()["draft"]
        assert all(topic in revised["text"] for topic in ["cycling", "kindness", "birdwatching"])
        assert "pottery" not in revised["text"]
        assert "patience" not in revised["text"]


def test_member_can_repair_two_unsafe_answers_without_deleting_the_interview(repository_url):
    path = "/api/me/profile-summary/draft"
    initial = {"generation": 0, "base_version": None}
    with open_repository(repository_url) as repo, client_for(repo, published=False) as client:
        login(client, "a")
        for answer in ("Email me at first@example.invalid", "Email me at second@example.invalid"):
            assert client.post("/api/me/interview/answers", json={"answer": answer}).status_code == 200
        assert client.post(path, json=initial).status_code == 400
        corrected = client.post(path, json={**initial, "correct_turn": 0, "answer": "I enjoy pottery."})
        assert corrected.status_code == 200
        assert corrected.json() == {"draft": None, "approved": None, "needs_correction": True}
        revised = client.post(path, json={**initial, "correct_turn": 1, "answer": "I value patience."})
        assert revised.status_code == 200
        assert revised.json()["draft"]["text"] == "Enjoys pottery. Values patience."
        assert revised.json()["approved"] is None
