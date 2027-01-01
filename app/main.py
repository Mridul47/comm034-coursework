import uuid
from concurrent.futures import ThreadPoolExecutor

from flask import Flask, jsonify, redirect, render_template, request, url_for
from google.cloud import firestore, storage

BUCKET = "comm034-mridulcoursework-uploads"
ANALYSES = ["words", "starts", "lengths"]

app = Flask(__name__)
# Cloud Run accepts requests up to 32 MiB
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024


def read_choices(form):
    typed = ",".join(form.getlist("analyses")).lower()
    chosen = [name.strip() for name in typed.split(",") if name.strip()]
    unknown = [name for name in chosen if name not in ANALYSES]
    return [name for name in ANALYSES if name in chosen], unknown


def save_upload(file, choices, db, bucket):
    """Record one file and save it. This starts the analyser function."""
    # A new ID for every upload so that the files with the same name do not clash
    file_id = uuid.uuid4().hex
    db.collection("submissions").document(file_id).set(
        {"filename": file.filename, "analyses": choices, "status": "processing"}
    )
    blob = bucket.blob(file_id)
    blob.metadata = {"analyses": ",".join(choices), "filename": file.filename}
    # Saving the file is the event that starts the analyser function
    blob.upload_from_file(file, content_type="text/plain")
    return file_id


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/batches")
def create_batch():
    """Take several files from the upload page and save them as one batch."""
    files = [file for file in request.files.getlist("files") if file.filename]
    choices, unknown = read_choices(request.form)
    if not files or not choices or unknown:
        message = "Choose at least one file and one analysis."
        return render_template("index.html", error=message), 400

    db = firestore.Client()
    bucket = storage.Client().bucket(BUCKET)
    # Save up to 8 files at a time instead of one after another
    with ThreadPoolExecutor(max_workers=8) as pool:
        file_ids = list(
            pool.map(lambda file: save_upload(file, choices, db, bucket), files)
        )

    batch_id = uuid.uuid4().hex
    db.collection("batches").document(batch_id).set(
        {
            "files": file_ids,
            "analyses": choices,
            "created": firestore.SERVER_TIMESTAMP,
        }
    )
    return redirect(url_for("batch_status", batch_id=batch_id), code=303)


@app.get("/api/batches/<batch_id>")
def batch_status(batch_id):
    """Return the record of every file in a batch, in upload order."""
    db = firestore.Client()
    batch = db.collection("batches").document(batch_id).get()
    if not batch.exists:
        return jsonify(error="No batch with this ID"), 404

    file_ids = batch.get("files")
    submissions = db.collection("submissions")
    # One request for all the files. Firestore can return them in any order
    found = db.get_all([submissions.document(file_id) for file_id in file_ids])
    records = {record.id: record.to_dict() for record in found}
    files = [{"id": file_id, **records[file_id]} for file_id in file_ids]
    finished = sum(file["status"] != "processing" for file in files)
    return jsonify(
        analyses=batch.get("analyses"),
        total=len(files),
        finished=finished,
        files=files,
    )


@app.post("/api/analyse")
def analyse():
    """Take one text file and the chosen analyses, and store the file."""
    file = request.files.get("file")
    if file is None or file.filename == "":
        return jsonify(error="Send a text file called 'file'"), 400

    choices, unknown = read_choices(request.form)
    if not choices or unknown:
        return jsonify(error=f"Choose from {ANALYSES}", unknown=unknown), 400

    bucket = storage.Client().bucket(BUCKET)
    file_id = save_upload(file, choices, firestore.Client(), bucket)
    return jsonify(id=file_id, analyses=choices, result=f"/api/results/{file_id}"), 202


@app.get("/api/results/<file_id>")
def results(file_id):
    """Return the record for one file, with results once it's done."""
    record = firestore.Client().collection("submissions").document(file_id).get()
    if not record.exists:
        return jsonify(error="No file with this ID"), 404
    return jsonify(record.to_dict())