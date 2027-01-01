from io import BytesIO
from unittest.mock import patch

from app.main import app


def send(names, choices):
    """Post files to the upload page, without touching Google Cloud."""
    files = [(BytesIO(b"The cat ran."), name) for name in names]
    data = {"files": files, "analyses": choices}
    with patch("app.main.storage") as storage, patch("app.main.firestore") as firestore:
        response = app.test_client().post("/batches", data=data)
        bucket = storage.Client.return_value.bucket.return_value
        saved = firestore.Client.return_value.collection.return_value.document
        return response, bucket, saved.return_value.set


def test_upload_page_opens():
    page = app.test_client().get("/")
    assert page.status_code == 200
    assert b"multiple" in page.data


def test_every_file_is_saved_in_one_batch():
    response, bucket, saved = send(["a.txt", "b.txt", "c.txt"], ["words", "lengths"])
    assert response.status_code == 303
    assert response.location.startswith("/batches/")
    file_ids = [call.args[0] for call in bucket.blob.call_args_list]
    assert len(set(file_ids)) == 3
    # The batch is the last record saved
    batch = saved.call_args.args[0]
    assert sorted(batch["files"]) == sorted(file_ids)
    assert batch["analyses"] == ["words", "lengths"]


def test_no_analysis_is_rejected():
    response, bucket, _ = send(["a.txt"], [])
    assert response.status_code == 400
    assert b"Choose at least one file" in response.data
    bucket.blob.assert_not_called()


def test_no_files_is_rejected():
    response, bucket, _ = send([], ["words"])
    assert response.status_code == 400
    bucket.blob.assert_not_called()


def open_batch(files, overdue=False):
    """Open the results page for a made-up batch."""
    batch = {
        "analyses": ["words"],
        "files": files,
        "total": len(files),
        "finished": sum(file["status"] != "processing" for file in files),
        "overdue": overdue,
    }
    with patch("app.main.load_batch", return_value=batch):
        return app.test_client().get("/batches/some-id").get_data(as_text=True)


def done(name, words):
    rows = [{"word": word, "count": 5} for word in words]
    return {"filename": name, "status": "done", "results": {"words": rows}}


def test_page_reloads_until_every_file_is_finished():
    waiting = {"filename": "b.txt", "status": "processing"}
    assert 'http-equiv="refresh"' in open_batch([done("a.txt", ["cat"]), waiting])
    assert 'http-equiv="refresh"' not in open_batch([done("a.txt", ["cat"])])
    assert 'http-equiv="refresh"' not in open_batch([waiting], overdue=True)


def test_page_compares_the_files():
    page = open_batch([done("a.txt", ["cat", "dog"]), done("b.txt", ["dog", "fox"])])
    assert "In the top 50 of every file:</strong> dog</p>" in page


def test_failed_file_shows_its_error():
    bad = {"filename": "photo.txt", "status": "failed", "error": "Not a text file"}
    assert "failed: Not a text file" in open_batch([done("a.txt", ["cat"]), bad])