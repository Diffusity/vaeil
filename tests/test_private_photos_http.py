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


def test_original_upload_retry_preserves_replacement_and_cannot_restore_deleted_photo(repository_url):
    with BytesIO() as buffer:
        with Image.new("RGB", (2, 1), "red") as image:
            image.save(buffer, format="PNG")
        replacement = buffer.getvalue()
    with open_repository(repository_url) as repo, client_for(repo) as client:
        login(client, "a")
        headers = {"Content-Type": "image/png", "Idempotency-Key": "bb2762d4-4597-4525-bc90-8715c43de445"}
        uploaded = client.post("/api/me/photos", content=PIXEL, headers=headers)
        assert uploaded.status_code == 201
        location = uploaded.headers["location"]
        assert client.put(location, content=replacement, headers={"Content-Type": "image/png"}).status_code == 204
        assert client.post("/api/me/photos", content=PIXEL, headers=headers).headers["location"] == location
        assert client.get(location).content == replacement
        assert client.post("/api/me/photos", content=replacement, headers=headers).status_code == 409
        assert client.delete(location).status_code == 204
        removed = client.post("/api/me/photos", content=PIXEL, headers=headers)
        assert removed.status_code == 410
        assert removed.json() == {"reason": "photo_removed"}
        assert client.get(location).status_code == 404


def test_photo_pixel_limit_is_separate_from_request_size(repository_url):
    compressed = BytesIO()
    with Image.new("1", (6000, 4100)) as image:
        image.save(compressed, format="PNG")
    with open_repository(repository_url) as repo, client_for(repo) as client:
        login(client, "a")
        uploaded = client.post("/api/me/photos", content=compressed.getvalue(), headers={"Content-Type": "image/png"})
        assert uploaded.status_code == 400
        assert uploaded.json() == {"reason": "invalid_photo"}
