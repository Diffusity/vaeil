"""Member preferences belong to the signed-in Member."""

from test_t7_http import login
from test_t10_http import client_for
from vaeil.adapters.persistence import open_repository

pytest_plugins = ["test_repository_contract"]


def test_member_saves_and_reopens_private_dating_cities(repository_url):
    path = "/api/me/preferences"
    with open_repository(repository_url) as repo, client_for(repo) as client:
        login(client, "a")
        saved = client.put(path, json={"dating_cities": ["Surat", "Ahmedabad"]})
        assert saved.status_code == 200
        assert client.get(path).json()["dating_cities"] == ["Surat", "Ahmedabad"]

        login(client, "b")
        other = client.get(path)
        assert other.status_code == 200
        assert other.json()["dating_cities"] == []
