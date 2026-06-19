import os
import mimetypes
from supabase import create_client

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "crimegpt-files")

supabase = None

if SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY:
    supabase = create_client(
        SUPABASE_URL,
        SUPABASE_SERVICE_ROLE_KEY
    )


def storage_enabled():
    return supabase is not None


def upload_file_to_storage(file, storage_path):
    content_type = (
        file.mimetype
        or mimetypes.guess_type(file.filename)[0]
        or "application/octet-stream"
    )

    file_bytes = file.read()

    supabase.storage.from_(SUPABASE_BUCKET).upload(
        storage_path,
        file_bytes,
        {
            "content-type": content_type
        }
    )

    return storage_path


def upload_bytes_to_storage(file_bytes, storage_path, content_type="text/plain"):
    supabase.storage.from_(SUPABASE_BUCKET).upload(
        storage_path,
        file_bytes,
        {
            "content-type": content_type
        }
    )

    return storage_path


def update_bytes_in_storage(file_bytes, storage_path, content_type="text/plain"):
    supabase.storage.from_(SUPABASE_BUCKET).update(
        storage_path,
        file_bytes,
        {
            "content-type": content_type
        }
    )

    return storage_path


def download_from_storage(storage_path):
    return supabase.storage.from_(SUPABASE_BUCKET).download(storage_path)


def create_signed_file_url(storage_path, expires_in=3600):
    response = supabase.storage.from_(SUPABASE_BUCKET).create_signed_url(
        storage_path,
        expires_in
    )

    if isinstance(response, dict):
        return (
            response.get("signedURL")
            or response.get("signedUrl")
            or response.get("signed_url")
            or response.get("data", {}).get("signedURL")
            or response.get("data", {}).get("signedUrl")
        )

    return None