# Private photo collection first slice

The #42 browser test reached the Profile and failed at the missing private photo collection. The new collection counts successful uploads, displays owner-scoped image tiles, and retries each failed upload independently. Retrying after a lost success response reuses the upload key and does not create a duplicate.

Verified the browser retry and reload, 751 Python tests, Ruff, assumption validation, TypeScript and the build. PostgreSQL variants were skipped locally. Primary photo selection, full-size viewing in the product, replacement and removal remain in #42.
