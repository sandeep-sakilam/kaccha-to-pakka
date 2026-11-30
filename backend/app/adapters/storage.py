"""File storage: S3 bucket in an Indian region; otherwise the database, local disk or memory."""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from sqlalchemy.orm import Session

from app.adapters.errors import AdapterError, NotConfiguredError
from app.core.config import Settings


class Storage(Protocol):
    name: str
    sandbox: bool

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str: ...
    def get(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def exists(self, key: str) -> bool: ...


@dataclass
class MemoryStorage:
    name: str = "memory"
    sandbox: bool = True
    blobs: dict[str, bytes] = field(default_factory=dict)

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        self.blobs[key] = data
        return key

    def get(self, key: str) -> bytes:
        if key not in self.blobs:
            raise AdapterError(f"missing blob {key}")
        return self.blobs[key]

    def delete(self, key: str) -> None:
        self.blobs.pop(key, None)

    def exists(self, key: str) -> bool:
        return key in self.blobs


class LocalStorage:
    name = "local"
    sandbox = True

    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if not p.is_relative_to(self.root):
            raise AdapterError("invalid storage key")
        return p

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return key

    def get(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except FileNotFoundError as exc:
            raise AdapterError(f"missing blob {key}") from exc

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._path(key).exists()


class DbStorage:
    """Files in PostgreSQL, encrypted. For hosts where the app and the worker share no disk
    (Railway, Render): both reach the same database. Originals are deleted after reading."""

    name = "db"
    sandbox = True

    def __init__(self, session_factory: Callable[[], Session] | None = None) -> None:
        if session_factory is None:
            from app.db.base import _session_factory

            session_factory = _session_factory()
        self._session = session_factory

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        from app.db.crypto import encrypt_bytes
        from app.db.models import StoredObject

        with self._session() as db:
            db.merge(StoredObject(key=key, content_type=content_type, data=encrypt_bytes(data)))
            db.commit()
        return key

    def get(self, key: str) -> bytes:
        from app.db.crypto import decrypt_bytes
        from app.db.models import StoredObject

        with self._session() as db:
            obj = db.get(StoredObject, key)
            if obj is None:
                raise AdapterError(f"missing blob {key}")
            return decrypt_bytes(obj.data)

    def delete(self, key: str) -> None:
        from app.db.models import StoredObject

        with self._session() as db:
            obj = db.get(StoredObject, key)
            if obj is not None:
                db.delete(obj)
                db.commit()

    def exists(self, key: str) -> bool:
        from app.db.models import StoredObject

        with self._session() as db:
            return db.get(StoredObject, key) is not None


class S3Storage:
    name = "s3"
    sandbox = False

    def __init__(self, settings: Settings) -> None:
        if not (settings.s3_bucket and settings.s3_access_key_id):
            raise NotConfiguredError("S3_BUCKET / S3_ACCESS_KEY_ID missing")
        import boto3

        self.bucket = settings.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url or None,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
        )

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            ServerSideEncryption="AES256",
        )
        return key

    def get(self, key: str) -> bytes:
        return bytes(self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read())

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
        except Exception:
            return False
        return True
