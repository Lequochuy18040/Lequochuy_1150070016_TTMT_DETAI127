"""Stream SHA-256 hashes from disk."""
import hashlib
from pathlib import Path

def checksum(path: Path) -> str:
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
