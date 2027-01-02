from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from app.cache import hash_file
from app.main import app

CAT = b"The cat ran."
DOG = b"The dog slept."
WORDS = [{"word": "cat", "count": 1}]


class FakeDatabase:
    """Keep records in a dictionary, in place of Firestore."""

    def __init__(self, files):
        self.data = {"files": files, "submissions": {}, "batches": {}}

    def collection(self, name):
        records = self.data[name]

        def snapshot(key):
            record = records.get(key)
            return SimpleNamespace(
                id=key,
                exists=record is not None,
                to_dict=lambda: record,
                get=lambda field: record[field],
            )

        return SimpleNamespace(
            document=lambda key: SimpleNamespace(
                get=lambda: snapshot(key),
                set=lambda record: records.update({key: record}),
            )
        )

    def get_all(self, documents):
        return [document.get() for document in documents]


def send(uploads, choices, files):
    """Upload files as a batch. Return the batch and the number analysed."""
    db = FakeDatabase(files)
    data = {
        "files": [(BytesIO(contents), name) for name, contents in uploads],
        "analyses": choices,
    }
    with patch("app.main.storage") as storage, patch("app.main.firestore") as firestore:
        firestore.Client.return_value = db
        client = app.test_client()
        page = client.post("/batches", data=data).location
        # Firestore fills in this time by itself
        for batch in db.data["batches"].values():
            batch["created"] = datetime.now(timezone.utc)
        batch = client.get(f"/api{page}").get_json()
        blob = storage.Client.return_value.bucket.return_value.blob.return_value
        return batch, blob.upload_from_file.call_count


def saved(contents, **record):
    return {hash_file(BytesIO(contents)): record}


def test_known_file_with_another_name_is_not_analysed():
    files = saved(CAT, filename="cat.txt", results={"words": WORDS})
    batch, analysed = send([("copy.txt", CAT)], ["words"], files)
    assert analysed == 0
    assert batch["finished"] == 1
    assert batch["files"][0]["filename"] == "copy.txt"
    assert batch["files"][0]["cached"] is True
    assert batch["files"][0]["results"] == {"words": WORDS}


def test_only_the_new_file_in_a_batch_is_analysed():
    files = saved(CAT, filename="cat.txt", results={"words": WORDS})
    batch, analysed = send([("cat.txt", CAT), ("dog.txt", DOG)], ["words"], files)
    assert analysed == 1
    assert [file["cached"] for file in batch["files"]] == [True, False]
    assert [file["status"] for file in batch["files"]] == ["done", "processing"]


def test_two_copies_in_one_batch_are_analysed_once():
    batch, analysed = send([("cat.txt", CAT), ("copy.txt", CAT)], ["words"], {})
    assert analysed == 1
    assert [file["cached"] for file in batch["files"]] == [False, True]


def test_missing_analysis_is_not_a_cache_hit():
    files = saved(CAT, filename="cat.txt", results={"words": WORDS})
    batch, analysed = send([("cat.txt", CAT)], ["words", "lengths"], files)
    assert analysed == 1
    assert batch["files"][0]["status"] == "processing"


def test_saved_error_is_shown_again():
    files = saved(CAT, filename="cat.txt", error="Not a text file")
    batch, analysed = send([("cat.txt", CAT)], ["words"], files)
    assert analysed == 0
    assert batch["files"][0]["error"] == "Not a text file"