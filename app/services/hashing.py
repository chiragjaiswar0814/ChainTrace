from __future__ import annotations

import hashlib
from typing import BinaryIO


def _stream_hash(fp: BinaryIO, hasher, chunk_size: int = 1024 * 1024) -> str:
    while True:
        chunk = fp.read(chunk_size)
        if not chunk:
            break
        hasher.update(chunk)
    return hasher.hexdigest()


def compute_md5_sha256(fp: BinaryIO) -> tuple[str, str]:
    pos = fp.tell()
    try:
        md5 = hashlib.md5()
        sha256 = hashlib.sha256()

        fp.seek(0)
        md5_hex = _stream_hash(fp, md5)

        fp.seek(0)
        sha256_hex = _stream_hash(fp, sha256)

        return md5_hex, sha256_hex
    finally:
        try:
            fp.seek(pos)
        except Exception:
            pass
