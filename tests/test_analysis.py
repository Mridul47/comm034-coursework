import pytest

from app.analysis import sentence_length_stats, top_sentence_starts, top_words

SAMPLE = """[Illustration: A cat]

Mr. Smith saw the cat. The cat ran! “Why?” said he.
The dog slept.

*** END OF THE BOOK ***
Licence licence licence.
"""


@pytest.fixture
def book(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text(SAMPLE, encoding="utf-8")
    return path


def test_top_words(book):
    words = dict(top_words(book))
    assert words["cat"] == 2
    assert "the" not in words
    assert "illustration" not in words
    assert "licence" not in words


def test_sentence_starts(book):
    assert dict(top_sentence_starts(book)) == {"the": 2, "mr": 1, "why": 1}


def test_sentence_lengths(book):
    # The four sentences have 5, 3, 3 and 3 words
    assert sentence_length_stats(book) == {
        "mean": 3.5,
        "median": 3,
        "std_dev": 0.87,
    }


def test_empty_file(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("", encoding="utf-8")
    assert top_words(path) == []
    assert top_sentence_starts(path) == []
    assert sentence_length_stats(path) == {"mean": 0, "median": 0, "std_dev": 0}