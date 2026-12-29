import tempfile
from pathlib import Path

import functions_framework
from google.cloud import firestore, storage

from analysis import sentence_length_stats, top_sentence_starts, top_words

# The name a user types, and the A1 function it runs
ANALYSES = {
    "words": top_words,
    "starts": top_sentence_starts,
    "lengths": sentence_length_stats,
}


def run_analyses(filename, choices):
    results = {}
    for name in choices:
        result = ANALYSES[name](filename)
        # Firestore can't store a list of pairs, so name each part
        if isinstance(result, list):
            result = [{"word": word, "count": count} for word, count in result]
        results[name] = result
    return results


@functions_framework.cloud_event
def analyse_upload(cloud_event):
    file = cloud_event.data
    metadata = file.get("metadata", {})
    # no choice, then running all 3 files
    chosen = metadata.get("analyses", "words,starts,lengths").split(",")
    choices = [name for name in ANALYSES if name in chosen]

    record = {"filename": metadata.get("filename", file["name"]), "analyses": choices}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "book.txt"
        blob = storage.Client().bucket(file["bucket"]).blob(file["name"])
        blob.download_to_filename(path)
        try:
            record["results"] = run_analyses(path, choices)
            record["status"] = "done"
        except UnicodeDecodeError:
            record["status"] = "failed"
            record["error"] = "This is not a UTF-8 text file"

    # The file's ID names the record where repeated event is used to overwrite it.
    firestore.Client().collection("submissions").document(file["name"]).set(record)
    print(f"{file['name']}: {record['status']}, ran {choices}")