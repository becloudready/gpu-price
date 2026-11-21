"""Object storage abstraction so the same pipeline runs against a local directory
(development, laptop runs), AWS S3 or Cloudflare R2."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from pathlib import Path


class Store(ABC):
    @abstractmethod
    def put(self, key: str, data: bytes) -> None: ...

    @abstractmethod
    def get(self, key: str) -> bytes | None:
        """Return the object, or None if it does not exist."""

    @abstractmethod
    def list(self, prefix: str) -> list[str]:
        """All keys under prefix, sorted."""


class LocalStore(Store):
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def put(self, key: str, data: bytes) -> None:
        p = self.root / key
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(p)  # atomic: readers never see a partial file

    def get(self, key: str) -> bytes | None:
        p = self.root / key
        return p.read_bytes() if p.is_file() else None

    def list(self, prefix: str) -> list[str]:
        base = self.root / prefix
        if base.is_file():
            return [prefix]
        if not base.exists():
            return []
        return sorted(str(p.relative_to(self.root)) for p in base.rglob("*") if p.is_file() and not p.name.endswith(".tmp"))


class S3Store(Store):
    """Any S3 API: AWS S3, or Cloudflare R2 via endpoint_url."""

    def __init__(self, bucket: str, client):
        self.bucket = bucket
        self.s3 = client

    def put(self, key: str, data: bytes) -> None:
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=data)

    def get(self, key: str) -> bytes | None:
        try:
            return self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except self.s3.exceptions.NoSuchKey:
            return None

    def list(self, prefix: str) -> list[str]:
        keys, token = [], None
        while True:
            kw = {"Bucket": self.bucket, "Prefix": prefix, **({"ContinuationToken": token} if token else {})}
            r = self.s3.list_objects_v2(**kw)
            keys += [o["Key"] for o in r.get("Contents", [])]
            if not r.get("IsTruncated"):
                return sorted(keys)
            token = r["NextContinuationToken"]


def _aws_store(bucket: str) -> S3Store:
    import boto3
    # Credentials come from the standard AWS chain: AWS_PROFILE, env keys, or an OIDC role in CI.
    session = boto3.Session(region_name=os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1")
    return S3Store(bucket, session.client("s3"))


def _r2_store(bucket: str, account_id: str, access_key: str, secret_key: str) -> S3Store:
    import boto3
    return S3Store(bucket, boto3.client(
        "s3", endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=access_key, aws_secret_access_key=secret_key, region_name="auto"))


def from_env(kind: str | None = None, local_dir: str | None = None) -> Store:
    """GPUP_STORAGE=local|s3|r2. S3 needs S3_BUCKET (+ AWS_PROFILE/AWS_REGION). R2 needs R2_BUCKET, R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY."""
    kind = kind or os.environ.get("GPUP_STORAGE", "local")
    if kind == "local":
        return LocalStore(local_dir or os.environ.get("GPUP_LOCAL_DIR", "lake"))
    if kind == "s3":
        if not os.environ.get("S3_BUCKET"):
            raise SystemExit("S3 storage selected but S3_BUCKET is not set")
        return _aws_store(os.environ["S3_BUCKET"])
    if kind == "r2":
        need = ["R2_BUCKET", "R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY"]
        missing = [k for k in need if not os.environ.get(k)]
        if missing:
            raise SystemExit(f"R2 storage selected but missing env: {', '.join(missing)}")
        return _r2_store(os.environ["R2_BUCKET"], os.environ["R2_ACCOUNT_ID"],
                       os.environ["R2_ACCESS_KEY_ID"], os.environ["R2_SECRET_ACCESS_KEY"])
    raise SystemExit(f"unknown storage {kind!r}")
