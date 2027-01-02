import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, redirect, render_template, request, url_for
from google.cloud import firestore, storage

from app.cache import file_status, find_records, hash_file

BUCKET = "comm034-mridulcoursework-uploads"
ANALYSES = ["words", "starts", "lengths"]
# A file that takes longer than this has probably failed
MAX_WAIT = timedelta(minutes=5)

app = Flask(__name__)
# Cloud Run accepts requests up to 32 MiB
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024


def read_choices(form):
    typed = ",".join(form.getlist("analyses")).lower()
    chosen = [name.strip() for name in typed.split(",") if name.strip()]
    unknown = [name for name in chosen if name not in ANALYSES]
    return [name for name in ANALYSES if name in chosen], unknown


def save_upload(file, file_hash, cached, choices, db, bucket):
    """Record one upload. Send the file to the analyser unless it's cached."""
    # A new ID for every upload so that the files with the same name do not clash
    file_id = uuid.uuid4().hex
    db.collection("submissions").document(file_id).set(
        {
            "filename": file.filename,
            "sha256": file_hash,
            "analyses": choices,
            "cached": cached,
            "created": firestore.SERVER_TIMESTAMP,
        }
    )
    if not cached:
        blob = bucket.blob(file_id)
        blob.metadata = {"analyses": ",".join(choices), "filename": file.filename}
        # Saving the file is the event that starts the analyser function
        blob.upload_from_file(file, content_type="text/plain")
    return file_id


def save_uploads(files, choices, db):
    """Check the cache for every file, then save them all. Return their IDs."""
    bucket = storage.Client().bucket(BUCKET)
    hashes = [hash_file(file) for file in files]
    records = find_records(db, hashes)
    known = {
        file_hash
        for file_hash in hashes
        if file_status(records.get(file_hash), choices) != "processing"
    }
    uploads = []
    for file, file_hash in zip(files, hashes):
        uploads.append((file, file_hash, file_hash in known))
        # Another copy in the same batch can use this file's results
        known.add(file_hash)

    # Save up to 8 files at a time instead of one after another
    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(
            pool.map(lambda upload: save_upload(*upload, choices, db, bucket), uploads)
        )


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/batches")
def create_batch():
    files = [file for file in request.files.getlist("files") if file.filename]
    choices, unknown = read_choices(request.form)
    if not files or not choices or unknown:
        message = "Choose at least one file and one analysis."
        return render_template("index.html", error=message), 400

    db = firestore.Client()
    file_ids = save_uploads(files, choices, db)
    batch_id = uuid.uuid4().hex
    db.collection("batches").document(batch_id).set(
        {
            "files": file_ids,
            "analyses": choices,
            "created": firestore.SERVER_TIMESTAMP,
        }
    )
    return redirect(url_for("batch_page", batch_id=batch_id), code=303)


def describe(file_id, submission, records):
    """Join one upload with the results saved under its hash."""
    record = records.get(submission["sha256"])
    status = file_status(record, submission["analyses"])
    file = {
        "id": file_id,
        "filename": submission["filename"],
        "sha256": submission["sha256"],
        "analyses": submission["analyses"],
        "cached": submission["cached"],
        "status": status,
    }
    if status == "done":
        # The record can hold more analyses than this user chose
        file["results"] = {
            name: record["results"][name] for name in submission["analyses"]
        }
    elif status == "failed":
        file["error"] = record["error"]
    return file


def load_batch(batch_id):
    """Return a batch and the record of every file in it, in upload order."""
    db = firestore.Client()
    batch = db.collection("batches").document(batch_id).get()
    if not batch.exists:
        return None

    file_ids = batch.get("files")
    uploads = db.collection("submissions")
    # One request for all the files. Firestore can return them in any order
    found = db.get_all([uploads.document(file_id) for file_id in file_ids])
    submissions = {upload.id: upload.to_dict() for upload in found}
    records = find_records(db, [item["sha256"] for item in submissions.values()])
    files = [describe(file_id, submissions[file_id], records) for file_id in file_ids]
    finished = sum(file["status"] != "processing" for file in files)
    age = datetime.now(timezone.utc) - batch.get("created")
    return {
        "analyses": batch.get("analyses"),
        "files": files,
        "total": len(files),
        "finished": finished,
        "overdue": finished < len(files) and age > MAX_WAIT,
    }


def shared_words(files, analysis):
    """Return the words that are in the top list of every file."""
    lists = [[row["word"] for row in file["results"][analysis]] for file in files]
    if len(lists) < 2:
        return []
    return [word for word in lists[0] if all(word in other for other in lists[1:])]


@app.get("/batches/<batch_id>")
def batch_page(batch_id):
    """Show the progress of a batch, and compare the files that are done."""
    batch = load_batch(batch_id)
    if batch is None:
        return render_template("index.html", error="That batch doesn't exist."), 404
    done = [file for file in batch["files"] if file["status"] == "done"]
    shared = {
        name: shared_words(done, name)
        for name in ("words", "starts")
        if name in batch["analyses"]
    }
    return render_template("batch.html", batch=batch, done=done, shared=shared)


@app.get("/api/batches/<batch_id>")
def batch_status(batch_id):
    """Return the same batch as JSON, for scripts and timings."""
    batch = load_batch(batch_id)
    if batch is None:
        return jsonify(error="No batch with this ID"), 404
    return jsonify(batch)


@app.post("/api/analyse")
def analyse():
    """Take one text file and the chosen analyses, and store the file."""
    file = request.files.get("file")
    if file is None or file.filename == "":
        return jsonify(error="Send a text file called 'file'"), 400

    choices, unknown = read_choices(request.form)
    if not choices or unknown:
        return jsonify(error=f"Choose from {ANALYSES}", unknown=unknown), 400

    file_id = save_uploads([file], choices, firestore.Client())[0]
    return jsonify(id=file_id, analyses=choices, result=f"/api/results/{file_id}"), 202


@app.get("/api/results/<file_id>")
def results(file_id):
    """Return one file, with its results once it's done."""
    db = firestore.Client()
    upload = db.collection("submissions").document(file_id).get()
    if not upload.exists:
        return jsonify(error="No file with this ID"), 404
    submission = upload.to_dict()
    records = find_records(db, [submission["sha256"]])
    return jsonify(describe(file_id, submission, records))