import uuid

from flask import Flask, jsonify, request
from google.cloud import firestore, storage

BUCKET = "comm034-mridulcoursework-uploads"
ANALYSES = ["words", "starts", "lengths"]

app = Flask(__name__)
# Cloud Run accepts requests up to 32 MiB
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024


def submission(file_id):
    """Return the database record for one uploaded file."""
    return firestore.Client().collection("submissions").document(file_id)


@app.get("/")
def index():
    return "COMM034 text analysis service is running."


@app.post("/api/analyse")
def analyse():
    """Take a text file and the chosen analyses, and store the file."""
    file = request.files.get("file")
    if file is None or file.filename == "":
        return jsonify(error="Send a text file called 'file'"), 400

    typed = ",".join(request.form.getlist("analyses")).lower()
    chosen = [name.strip() for name in typed.split(",") if name.strip()]
    unknown = [name for name in chosen if name not in ANALYSES]
    if not chosen or unknown:
        return jsonify(error=f"Choose from {ANALYSES}", unknown=unknown), 400
    choices = [name for name in ANALYSES if name in chosen]

    # A new ID for every upload, so files with the same name don't clash
    file_id = uuid.uuid4().hex
    submission(file_id).set(
        {"filename": file.filename, "analyses": choices, "status": "processing"}
    )
    blob = storage.Client().bucket(BUCKET).blob(file_id)
    blob.metadata = {"analyses": ",".join(choices), "filename": file.filename}
    # Saving the file is the event that starts the analyser function
    blob.upload_from_file(file, content_type="text/plain")

    return jsonify(id=file_id, analyses=choices, result=f"/api/results/{file_id}"), 202


@app.get("/api/results/<file_id>")
def results(file_id):
    """Return the record for one file, with results once it's done."""
    record = submission(file_id).get()
    if not record.exists:
        return jsonify(error="No file with this ID"), 404
    return jsonify(record.to_dict())