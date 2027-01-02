"""Recognise files users has already seen by their contents."""
import hashlib


def hash_file(file):
    """Return the SHA-256 hash of an uploaded file's contents."""
    data = file.read()
    # Go back to the start, so the file can still be saved to the bucket
    file.seek(0)
    return hashlib.sha256(data).hexdigest()


def find_records(db, hashes):
    """Look up many hashes in one request. Return the saved records by hash."""
    files = db.collection("files")
    found = db.get_all([files.document(file_hash) for file_hash in set(hashes)])
    return {record.id: record.to_dict() for record in found if record.exists}


def file_status(record, choices):
    """Say if a saved record has everything the user chose."""
    if record is None:
        return "processing"
    if "error" in record:
        return "failed"
    if all(name in record["results"] for name in choices):
        return "done"
    return "processing"