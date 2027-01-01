"""Time the sample books one at a time, then all at once."""
import statistics
import time
from pathlib import Path

import requests

URL = "https://text-analysis-1080955310359.europe-west1.run.app"
BOOKS = sorted(Path("SampleTexts").glob("*.txt"))
ROUNDS = 3


def time_batch(books):
    """Upload the books as one batch and return the seconds until all are done."""
    uploads = [("files", (book.name, book.read_bytes())) for book in books]
    choices = {"analyses": "words,starts,lengths"}

    start = time.perf_counter()
    response = requests.post(
        f"{URL}/batches", files=uploads, data=choices, allow_redirects=False
    )
    response.raise_for_status()
    batch_id = response.headers["Location"].rsplit("/", 1)[-1]
    while True:
        batch = requests.get(f"{URL}/api/batches/{batch_id}").json()
        if batch["finished"] == batch["total"]:
            break
        if batch["overdue"]:
            raise SystemExit(f"Batch {batch_id} didn't finish")
        time.sleep(0.25)
    seconds = time.perf_counter() - start

    if any(file["status"] != "done" for file in batch["files"]):
        raise SystemExit(f"A file in batch {batch_id} failed")
    return seconds


print(f"Warming up, then timing {len(BOOKS)} books")
time_batch(BOOKS[:1])

one_at_a_time, all_at_once = [], []
for number in range(1, ROUNDS + 1):
    one_at_a_time.append(sum(time_batch([book]) for book in BOOKS))
    all_at_once.append(time_batch(BOOKS))
    print(
        f"Round {number}: one at a time {one_at_a_time[-1]:.1f} s, "
        f"all at once {all_at_once[-1]:.1f} s"
    )

slow, fast = statistics.median(one_at_a_time), statistics.median(all_at_once)
print(f"Median: {slow:.1f} s against {fast:.1f} s, {slow / fast:.1f} times faster")