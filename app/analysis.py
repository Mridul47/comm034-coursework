import re
import statistics
from collections import Counter

# Stop words from Figure 1 of the coursework brief
STOP_WORDS = set("""
i me my myself we our ours ourselves you your yours yourself yourselves
he him his himself she her hers herself it its itself they them their
theirs themselves what which who whom this that these those am is are was
were be been being have has had having do does did doing a an the and but
if or because as until while of at by for with about against between into
through during before after above below to from up down in out on off over
under again further then once here there when where why how all any both
each few more most other some such no nor not only own same so than too
very s t can will just don should now
""".split())


def read_book(filename):
    """Read a text file and remove the licence and picture captions."""
    with open(filename, encoding="utf-8-sig") as f:
        text = f.read()
    text = text.split("*** END OF")[0]
    return re.sub(r"\[Illustration[^\]]*\]", " ", text)


def get_words(text):
    """Return every word in lowercase, without punctuation or numbers."""
    return re.findall(r"[^\W\d_]+", text.lower())


def get_sentences(text):
    """Split text into sentences."""
    # Remove the dot from titles, so "Mr." doesn't end a sentence
    text = re.sub(r"\b(Mr|Mrs|Ms|Dr|St)\.", r"\1", text)
    # Split at blank lines, or after . ! ? when a capital letter comes next
    parts = re.split(
        r"\n\s*\n|(?<=[.!?])[”’\"')_]*\s+(?=[“‘\"'(_]*[A-Z])", text
    )
    return [part for part in parts if get_words(part)]


def top_words(filename):
    """Return the 50 most used words, ignoring stop words."""
    words = get_words(read_book(filename))
    kept = [word for word in words if word not in STOP_WORDS]
    return Counter(kept).most_common(50)


def top_sentence_starts(filename):
    """Return the 30 words that most often start a sentence."""
    sentences = get_sentences(read_book(filename))
    first_words = [get_words(sentence)[0] for sentence in sentences]
    return Counter(first_words).most_common(30)


def sentence_length_stats(filename):
    """Return the mean, median and standard deviation of sentence length."""
    sentences = get_sentences(read_book(filename))
    lengths = [len(get_words(sentence)) for sentence in sentences]
    if not lengths:
        return {"mean": 0, "median": 0, "std_dev": 0}
    return {
        "mean": round(statistics.mean(lengths), 2),
        "median": statistics.median(lengths),
        "std_dev": round(statistics.pstdev(lengths), 2),
    }


if __name__ == "__main__":
    book = "SampleTexts/PrideAndPrejudice.txt"
    print("Top words:", top_words(book))
    print("Sentence starts:", top_sentence_starts(book))
    print("Sentence lengths:", sentence_length_stats(book))