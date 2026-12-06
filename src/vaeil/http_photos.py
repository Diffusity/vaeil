"""Private Member photo uploads and authenticated full-size views."""
from asyncio import Semaphore
from io import BytesIO
from uuid import UUID

from fastapi import Depends, Request, Response
from PIL import Image
from starlette.concurrency import run_in_threadpool

from vaeil.domain.authentication import AccessDeniedError, Role

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_PHOTO_PIXELS = 24_000_000
PHOTO_FORMATS = {"image/png": "PNG", "image/jpeg": "JPEG"}


def is_decodable_photo(content: bytes, image_format: str) -> bool:
    try:
        with Image.open(BytesIO(content), formats=[image_format]) as photo:
            if photo.width * photo.height > MAX_PHOTO_PIXELS:
                return False
            photo.verify()
        with Image.open(BytesIO(content), formats=[image_format]) as photo:
            photo.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return False
    return True


def attach_photo_routes(app, provider, *, actor, check_origin, safe_response):
    photo_decoder = Semaphore(1)

    async def validated_image(request: Request, principal):
        if principal.role is not Role.MEMBER:
            raise AccessDeniedError("Access is not permitted.")
        media_type = request.headers.get("content-type", "").lower()
        image_format = PHOTO_FORMATS.get(media_type)
        if image_format is None:
            return safe_response({"reason": "unsupported_photo"}, 415)

        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > MAX_UPLOAD_BYTES:
                return safe_response({"reason": "photo_too_large"}, 413)
            content.extend(chunk)
        image = bytes(content)
        async with photo_decoder:
            if not await run_in_threadpool(is_decodable_photo, image, image_format):
                return safe_response({"reason": "invalid_photo"}, 400)
        return media_type, image

    @app.post("/api/me/photos", dependencies=[Depends(check_origin)])
    async def upload(request: Request, principal=Depends(actor), application=Depends(provider)):
        result = await validated_image(request, principal)
        if isinstance(result, Response):
            return result
        media_type, image = result

        upload_key = request.headers.get("idempotency-key")
        if upload_key is not None:
            try:
                upload_key = str(UUID(upload_key))
            except ValueError:
                return safe_response({"reason": "invalid_upload_key"}, 400)
        photo_id = await run_in_threadpool(application.upload_private_photo, principal, media_type, image, upload_key)
        if photo_id is None:
            return safe_response({"reason": "photo_removed"}, 410)
        response = safe_response({"photo_id": photo_id}, 201)
        response.headers["Location"] = f"/api/me/photos/{photo_id}"
        return response

    @app.get("/api/me/photos")
    def collection(principal=Depends(actor), application=Depends(provider)):
        return safe_response(application.list_private_photos(principal))

    def changed_response(changed):
        if not changed:
            return safe_response({"reason": "not_found"}, 404)
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    @app.put("/api/me/photos/{photo_id}/primary", dependencies=[Depends(check_origin)])
    def designate(photo_id: str, principal=Depends(actor), application=Depends(provider)):
        return changed_response(application.designate_photo(principal, photo_id))

    @app.put("/api/me/photos/{photo_id}", dependencies=[Depends(check_origin)])
    async def replace(photo_id: str, request: Request, principal=Depends(actor), application=Depends(provider)):
        result = await validated_image(request, principal)
        if isinstance(result, Response):
            return result
        changed = await run_in_threadpool(application.replace_private_photo, principal, photo_id, *result)
        return changed_response(changed)

    @app.delete("/api/me/photos/{photo_id}", dependencies=[Depends(check_origin)])
    def remove(photo_id: str, principal=Depends(actor), application=Depends(provider)):
        return changed_response(application.remove_private_photo(principal, photo_id))

    @app.get("/api/me/photos/{photo_id}")
    def view(photo_id: str, principal=Depends(actor), application=Depends(provider)):
        photo = application.read_private_photo(principal, photo_id)
        if photo is None:
            return safe_response({"reason": "not_found"}, 404)
        media_type, content = photo
        return Response(content, media_type=media_type, headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        })
