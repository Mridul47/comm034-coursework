from io import BytesIO
from unittest.mock import patch

import pytest

from app.main import app


def send(choices, with_file=True):
    """Post a small file to the app, without touching Google Cloud."""
    data = {"analyses": choices}
    if with_file:
        data["file"] = (BytesIO(b"The cat ran."), "cat.txt")
    with patch("app.main.storage") as storage, patch("app.main.firestore"):
        response = app.test_client().post("/api/analyse", data=data)
        blob = storage.Client.return_value.bucket.return_value.blob.return_value
        return response, blob


def test_choices_are_attached_to_the_file():
    response, blob = send("lengths, words")
    assert response.status_code == 202
    assert blob.metadata == {"analyses": "words,lengths", "filename": "cat.txt"}
    blob.upload_from_file.assert_called_once()


@pytest.mark.parametrize("choices", ["", "verbs", "words,verbs"])
def test_bad_choices_are_rejected(choices):
    response, blob = send(choices)
    assert response.status_code == 400
    blob.upload_from_file.assert_not_called()


def test_missing_file_is_rejected():
    response, _ = send("words", with_file=False)
    assert response.status_code == 400