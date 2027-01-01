import hashlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from main import analyse_upload

BOOK = b"The cat ran. The dog slept."


def run(contents, analyses, saved=None):
    """Run the function on a made-up upload, without touching Google Cloud."""
    event = SimpleNamespace(
        data={
            "bucket": "uploads",
            "name": "some-id",
            "metadata": {"analyses": analyses, "filename": "cat.txt"},
        }
    )
    with patch("main.storage") as storage, patch("main.firestore") as firestore:
        blob = storage.Client.return_value.bucket.return_value.blob.return_value
        blob.download_to_filename.side_effect = lambda path: Path(path).write_bytes(contents)
        document = firestore.Client.return_value.collection.return_value.document
        document.return_value.get.return_value.to_dict.return_value = saved
        analyse_upload(event)
        return document


def test_results_are_saved_under_the_hash():
    document = run(BOOK, "words,lengths")
    document.assert_called_once_with(hashlib.sha256(BOOK).hexdigest())
    record = document.return_value.set.call_args.args[0]
    assert record["filename"] == "cat.txt"
    assert set(record["results"]) == {"words", "lengths"}


def test_only_missing_analyses_run():
    saved = {"filename": "first.txt", "results": {"words": []}}
    document = run(BOOK, "words,lengths", saved)
    record = document.return_value.set.call_args.args[0]
    assert set(record["results"]) == {"lengths"}
    assert record["filename"] == "first.txt"
    # Without merge, the saved words would be lost
    assert document.return_value.set.call_args.kwargs == {"merge": True}


def test_nothing_runs_when_everything_is_saved():
    saved = {"filename": "first.txt", "results": {"words": []}}
    document = run(BOOK, "words", saved)
    document.return_value.set.assert_not_called()


def test_file_that_is_not_text_saves_an_error():
    document = run(b"\xff\xfe\x00", "words")
    record = document.return_value.set.call_args.args[0]
    assert "error" in record
    assert "results" not in record