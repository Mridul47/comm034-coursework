import hashlib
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

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "book.txt"
        blob = storage.Client().bucket(file["bucket"]).blob(file["name"])
        blob.download_to_filename(path)

        # The hash of the contents names the record, so each book has only one
        file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        record = firestore.Client().collection("files").document(file_hash)
        saved = record.get().to_dict() or {}
        missing = [name for name in choices if name not in saved.get("results", {})]
        if not missing:
            print(f"{file['name']}: nothing to run, all results are saved")
            return

        new = {
            "filename": saved.get("filename", metadata.get("filename", file["name"])),
            "analysed_at": firestore.SERVER_TIMESTAMP,
        }
        try:
            new["results"] = run_analyses(path, missing)
        except UnicodeDecodeError:
            new["error"] = "This is not a UTF-8 text file"

    # merge adds the new results and keeps the ones already saved
    record.set(new, merge=True)
    print(f"{file['name']}: {new.get('error', 'done')}, ran {missing}")