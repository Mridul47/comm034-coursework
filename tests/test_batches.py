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
    assert "/api/batches/" in response.location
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