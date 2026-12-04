# FP04 first slice — private photo upload and retrieval

Branch `issue/42` starts at the full-product UI baseline `aca98b8`. The approved HTTP test in `tests/test_private_photos_http.py` first failed because an authenticated Member's upload returned 404. After implementation, the SQLite case passed. It verifies the owner's original PNG, a non-cacheable response, and denial when another signed-in Member requests the same URL. The PostgreSQL contract requires the CI or disposable local PostgreSQL configuration.

Uploads use the existing same-origin session and repository transaction. The database stores the Member's private image bytes. This first slice accepts PNG or JPEG with a matching signature and at most 8 MiB per request. Collection controls, upload retry and successful-count behavior remain in issue #42.
