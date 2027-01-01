"""Recognise files we've already seen by their contents."""
import hashlib


def hash_file(file):
    """Return the SHA-256 hash of an uploaded file's contents."""
    data = file.read()
    # Go back to the start, so the file can still be saved to the bucket
    file.seek(0)
    return hashlib.sha256(data).hexdigest()