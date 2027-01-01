# Coursework notes

## Services turned on (A6)

- Setup: run, cloudbuild, artifactregistry, compute
- A2: cloudfunctions, eventarc, pubsub, firestore

## What I created (A6)

| What         | Name                             | Settings                               |
| ------------ | -------------------------------- | -------------------------------------- |
| Bucket       | comm034-mridulcoursework-uploads | europe-west1, not public               |
| Database     | Firestore (default)              | europe-west1, native mode              |
| Function     | analyse-upload                   | python313, 512Mi, max 20 instances     |
| Web app      | text-analysis (Cloud Run)        | 512Mi, max 3 instances, open to anyone |
| Test service | comm034-hello (Cloud Run)        | From setup, can be deleted             |

Firestore has two collections: submissions (one record per file) and batches (the list of files uploaded together).

## Roles granted (A6)

| Account                         | Role                            | Why                                       |
| ------------------------------- | ------------------------------- | ----------------------------------------- |
| Default compute service account | roles/run.builder               | Builds and deploys the container          |
| analyser                        | roles/storage.objectViewer      | Reads uploaded files (this bucket only)   |
| analyser                        | roles/datastore.user            | Saves results in Firestore                |
| analyser                        | roles/eventarc.eventReceiver    | Receives "new file" events                |
| analyser                        | roles/run.invoker               | Lets the event start the function         |
| webapp                          | roles/storage.objectCreator     | Adds files to the bucket (this bucket only) |
| webapp                          | roles/datastore.user            | Saves and reads submission records        |
| Cloud Storage service account   | roles/pubsub.publisher          | Sends an event when a file arrives        |

## Decisions

- I'm using europe-west1 because Cloud Run is in a cheaper price group there than in London.
- The default compute account has roles/editor, which is too broad. Each service should have its own account with only the roles it needs.
- The user's choices are saved as metadata on the file. The function reads them from the event and knows what to run without looking anything up.
- Each upload gets a new ID, so two files with the same name don't overwrite each other.
- A3: each file starts its own function run, so Google analyses the files in parallel. The web app only saves them, up to 8 at a time.
- A3: books are compared by rank, because longer books have higher word counts.

## Timings (A3)

14 books, middle result of 3 rounds, run with scripts/time_batches.py:

- One at a time: 70.4 s
- All at once: 10.5 s (6.7 times faster)

## Problems and fixes

- The first function deploy failed because the Eventarc service agent's permission hadn't taken effect yet. I ran the same command again a few minutes later and it worked.
- A3: tests failed with "TemplateNotFound" because the HTML files weren't in app/templates, where Flask looks for them. Moving them there fixed it.