from io import BytesIO

from werkzeug.datastructures import FileStorage

from app.cache import hash_file


def upload(contents, name):
    """Make a file like the ones Flask gives us."""
    return FileStorage(BytesIO(contents), filename=name)


def test_same_contents_with_another_name_match():
    first = hash_file(upload(b"The cat ran.", "cat.txt"))
    second = hash_file(upload(b"The cat ran.", "copy.txt"))
    assert first == second


def test_one_changed_letter_does_not_match():
    first = hash_file(upload(b"The cat ran.", "cat.txt"))
    second = hash_file(upload(b"The cat ram.", "cat.txt"))
    assert first != second


def test_file_can_still_be_read_after_hashing():
    file = upload(b"The cat ran.", "cat.txt")
    hash_file(file)
    assert file.read() == b"The cat ran."