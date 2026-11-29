"""Members can retrieve their uploaded photo only through their own session."""

from base64 import b64decode
from io import BytesIO

from PIL import Image

from test_t7_http import client_for, login
from vaeil.adapters.persistence import open_repository

pytest_plugins = ["test_repository_contract"]

# A complete, one-pixel PNG, with no private metadata.
PIXEL = b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4"
    "z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
)


def test_only_owner_can_retrieve_uploaded_photo(repository_url):
    with open_repository(repository_url) as repo, client_for(repo) as client:
        login(client, "a")
        uploaded = client.post("/api/me/photos", content=PIXEL, headers={"Content-Type": "image/png"})
        assert uploaded.status_code == 201
        location = uploaded.headers["location"]
        viewed = client.get(location)
        assert viewed.status_code == 200
        assert viewed.headers["content-type"] == "image/png"
        assert viewed.headers["cache-control"] == "no-store"
        assert viewed.content == PIXEL

        login(client, "b")
        denied = client.get(location)
        assert denied.status_code == 404
        assert PIXEL not in denied.content


def test_upload_requires_a_decodable_photo(repository_url):
    with open_repository(repository_url) as repo, client_for(repo) as client:
        login(client, "a")
        headers = {"Content-Type": "image/png"}
        for invalid_image in (PIXEL[:8], PIXEL[:-20]):
            uploaded = client.post("/api/me/photos", content=invalid_image, headers=headers)
            assert uploaded.status_code == 400
            assert uploaded.json() == {"reason": "invalid_photo"}


def test_photo_pixel_limit_is_separate_from_request_size(repository_url):
    compressed = BytesIO()
    with Image.new("1", (6000, 4100)) as image:
        image.save(compressed, format="PNG")
    with open_repository(repository_url) as repo, client_for(repo) as client:
        login(client, "a")
        uploaded = client.post("/api/me/photos", content=compressed.getvalue(), headers={"Content-Type": "image/png"})
        assert uploaded.status_code == 400
        assert uploaded.json() == {"reason": "invalid_photo"}
