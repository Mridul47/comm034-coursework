# Coursework notes

## Services turned on (A6)

- run, cloudbuild, artifactregistry, compute

## Roles granted (A6)

| Account                         | Role              | Why                              |
| ------------------------------- | ----------------- | -------------------------------- |
| Default compute service account | roles/run.builder | Builds and deploys the container |

## Decisions

- Using europe-west1 because Cloud Run is in a cheaper price group there than in London.
- The default compute account has roles/editor, which is too broad. Each service should have its own account with only the roles it needs.

## Problems and fixes

- (here if necessary, will be adding all the points)
