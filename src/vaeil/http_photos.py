"""Private Member photo uploads and authenticated full-size views."""
from fastapi import Depends, Request, Response
from starlette.concurrency import run_in_threadpool

from vaeil.domain.authentication import AccessDeniedError, Role

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
PHOTO_SIGNATURES = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}


def attach_photo_routes(app, provider, *, actor, check_origin, safe_response):
    @app.post("/api/me/photos", dependencies=[Depends(check_origin)])
    async def upload(request: Request, principal=Depends(actor), application=Depends(provider)):
        if principal.role is not Role.MEMBER:
            raise AccessDeniedError("Access is not permitted.")
        media_type = request.headers.get("content-type", "").lower()
        signature = PHOTO_SIGNATURES.get(media_type)
        if signature is None:
            return safe_response({"reason": "unsupported_photo"}, 415)

        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > MAX_UPLOAD_BYTES:
                return safe_response({"reason": "photo_too_large"}, 413)
            content.extend(chunk)
        if not content.startswith(signature):
            return safe_response({"reason": "invalid_photo"}, 400)

        photo_id = await run_in_threadpool(application.upload_private_photo, principal, media_type, bytes(content))
        response = safe_response({"photo_id": photo_id}, 201)
        response.headers["Location"] = f"/api/me/photos/{photo_id}"
        return response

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
