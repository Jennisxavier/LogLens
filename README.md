# LogLens

LogLens is a hands-on project for learning how to analyze Linux system and application logs while preparing for a software engineering internship. The goal is to build a tool that can filter events by severity, count recurring errors, and help trace what happened before and after a failure.

## Exploring the sample

`sample.log` contains 30 synthetic events from a fictional Linux host. Each line uses the same simplified format so you can practice identifying fields across different services.

```text
2026-12-20T08:00:08Z ERROR lab01 inventory-api[856]: Connection to PostgreSQL at 127.0.0.1:5432 refused
```

The fields are the UTC timestamp (the `Z` means UTC), severity, hostname, source, and message. A number in brackets is the process ID when available.

- **INFO** records routine events such as a service starting.
- **WARNING** flags a condition that may need attention.
- **ERROR** records a failed operation.
- **DEBUG** gives extra detail about what a program did.

Try following the database connection error above. Which line shows that PostgreSQL became ready, and how many seconds passed before the application connected?

## Running LogLens v1.7 with Docker Compose

From the project folder on your Intel Mac, use Rancher Desktop with its Docker
engine running. Compose uses the native architecture by default. The image
installs its own Python dependencies, so your Mac's virtual environment is
optional for this workflow.

Check the configuration without building or starting anything.

```sh
docker compose config --quiet
```

When ready, build and start the LogLens service.

```sh
docker compose up --build -d loglens
docker compose ps loglens
curl -fsS http://127.0.0.1:8080/api/health
```

Open [the dashboard](http://127.0.0.1:8080/) or
[analysis history](http://127.0.0.1:8080/history). Use port **8080** in the
API examples below when using Compose. Flask listens on all interfaces
inside the container on port 5050. Compose publishes that port only on
the Mac's IPv4 loopback address, `127.0.0.1:8080`. This setup uses Flask's
development server for local learning.

To view recent output or stop only this project's LogLens service, run the
corresponding command.

```sh
docker compose logs --tail=50 loglens
docker compose stop loglens
docker compose start loglens
```

### SQLite persistence

Compose mounts the named volume `history` at `/app/data`. The environment
variable `LOGLENS_DATABASE` points to `/app/data/loglens.sqlite3`. The
container starts with its own history, separate from your Mac's local database.
The volume keeps records across container replacement under the same Compose
project name. Removing the volume deletes that history. Avoid
`docker compose down -v` if you want to keep it.

To check persistence after launch, upload `sample.log`, open History, and
recreate the service with `docker compose up -d --force-recreate loglens`.
Reload History and check that the row is still present. The health check
only tests HTTP responsiveness. It does not write to SQLite.

### Reading the Dockerfile

| Instruction | What it does |
| --- | --- |
| `FROM python:3.12-slim` | Starts with a compact Linux image containing Python 3.12. |
| `ENV` | Disables Python bytecode cache files, sends output to container logs immediately and sets the default SQLite path. |
| `WORKDIR /app` | Creates and selects the directory for subsequent commands and relative copy destinations. |
| `COPY requirements.txt ./` | Copies the dependency list first so Docker can reuse the installation layer when only application code changes. |
| `RUN python -m pip install ...` | Installs the listed packages during the build and skips pip's download cache. |
| `RUN groupadd ...` | Creates a dedicated group and user with ID 10001 and gives them write access to the history directory. SQLite needs directory access for its transaction files. |
| `COPY app.py ...` | Copies the Python modules and synthetic sample into the image. |
| `COPY templates/ ...` | Adds the dashboard, analytics and history HTML templates. |
| `COPY static/ ...` | Adds the CSS and JavaScript used by the browser. |
| `USER loglens` | Runs the application and health check as the unprivileged account. |
| `EXPOSE 5050` | Documents the internal HTTP port. Compose controls its host mapping. |
| `HEALTHCHECK` | Uses Python's built-in HTTP client to request `/api/health` every 30 seconds. Docker marks the container unhealthy after three consecutive failures following the startup grace period. |
| `CMD` | Starts Flask with the container network settings, debugging and automatic reload disabled. |

The `.dockerignore` file excludes everything by default, then allows the
specific runtime files, including `sample.log`. Private logs, virtual
environments, Git history, credentials, caches and local databases stay out
of the build context. Add any new runtime files to the allowlist when needed.

## Running LogLens v1.7 without Docker

From the project directory, use a Python virtual environment with the packages in
`requirements.txt`. For a fresh checkout, run `python3 -m venv venv` first.

```sh
source venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open [the local dashboard](http://127.0.0.1:5050/) to upload logs, view error
charts, adjust spike alerts, search entries and export visible rows to CSV.
The development server listens only on the local machine. Press Ctrl+C to stop it.
For a terminal summary, run `python analyzer.py`.

The local SQLite path defaults to `loglens.sqlite3` in the project folder.
To override it, set `LOGLENS_DATABASE` to a file in an existing writable
directory before startup, for example
`LOGLENS_DATABASE="$HOME/loglens.sqlite3" python app.py`.

## Analysis history

Open [Analysis history](http://127.0.0.1:5050/history) to see previous uploads,
newest first. The cards total uploads, valid entries, errors and skipped lines
across the remaining records. The dashboard and API share one local history.

Python's built-in `sqlite3` creates the configured database on
first history access or successful upload. No database server is required.
The file persists across restarts and Git ignores it. Filenames are visible
in history, so avoid sensitive names.

Each row of `analysis_history` describes one successful upload.

| Column | SQLite type | Meaning |
| --- | --- | --- |
| `id` | INTEGER PRIMARY KEY | Unique record number |
| `filename` | TEXT | Uploaded filename |
| `analyzed_at` | TEXT | UTC time of analysis |
| `total_entries` | INTEGER | Valid lines |
| `info_count`, `warning_count`, `error_count`, `debug_count` | INTEGER | Valid lines at each severity |
| `skipped_lines` | INTEGER | Lines the parser skipped |

Raw log lines, messages and chart data are never written to SQLite. To see
the full report again, upload the file again. Each fresh submission creates
a new row. Viewing the sample, refreshing a dashboard upload, and failed
uploads do not create rows. Each successful API POST counts separately.

**Delete** removes one summary permanently. The form sends a POST to
`/history/<id>/delete` with a CSRF token tied to the browser session. Flask
rejects missing or mismatched tokens with HTTP 403. The local signing key
changes when the server restarts, so reload open forms after a restart.
Dashboard forms use single-use IDs to recognize resubmissions. Only the ten
most recent pending forms stay active. An expired form displays a notice
and can be submitted again from the freshly rendered dashboard.

## REST API

Run the curl examples in a second terminal from the project directory while
the server is running. Every successful request returns HTTP 200 and a JSON
object with the result in `data` and `error` set to `null`. On failure, `data`
is `null` and `error` contains a message. For example, an invalid level returns
HTTP 400.

```json
{"data":null,"error":"Level must be INFO, WARNING, ERROR or DEBUG."}
```

### GET /api/health

Check that the Flask server responds. This check does not read a log file.

```sh
curl -sS http://127.0.0.1:5050/api/health
```

```json
{"data":{"status":"ok"},"error":null}
```

### GET /api/summary

Get totals and error analytics for the synthetic `sample.log` file.

```sh
curl -sS http://127.0.0.1:5050/api/summary
```

```json
{
  "data": {
    "counts": {"INFO": 17, "WARNING": 4, "ERROR": 3, "DEBUG": 6},
    "total": 30,
    "skipped": 0,
    "analytics": {
      "timeline": [["2026-12-20T08:00", 1], ["2026-12-20T08:05", 2]],
      "peak": 2,
      "services": [["backup-inventory", 2], ["inventory-api", 1]],
      "repeats": []
    }
  },
  "error": null
}
```

`total` counts valid entries and `skipped` counts malformed or blank lines.
The timeline pairs each UTC minute containing errors with its error count.
`peak` is the largest count in one minute. The service list pairs the top five
failing services with their counts, grouping process IDs together. The repeats
list pairs each exact error message seen at least twice with its count.

### GET /api/logs

Read sample entries in file order. Both filters are optional and case-insensitive.
`level` matches one severity exactly. `search` looks for a substring in the
timestamp, severity, host, source or message. When both are present, an entry
must match both. Supply each parameter at most once. Blank values, unknown
parameters and unsupported levels return HTTP 400.

```sh
curl -sS http://127.0.0.1:5050/api/logs
curl -sS 'http://127.0.0.1:5050/api/logs?level=ERROR'
curl -sS -G http://127.0.0.1:5050/api/logs \
  --data-urlencode 'level=ERROR' --data-urlencode 'search=permission denied'
```

The last command returns one matching entry.

```json
{
  "data": {
    "count": 1,
    "logs": [{
      "timestamp": "2026-12-20T08:05:02Z",
      "severity": "ERROR",
      "host": "lab01",
      "source": "backup-inventory[1105]",
      "message": "Cannot create /mnt/backup/inventory.sql.gz: Permission denied"
    }]
  },
  "error": null
}
```

A valid query with no matches returns HTTP 200 with `count` equal to zero and
an empty `logs` array.

### POST /api/analyze

Send one UTF-8 `.log` or `.txt` file up to 5 MiB (5,242,880 bytes).
The `-F` option makes curl send a multipart form. The field must be named
`file`, and the `@` tells curl to read the file from your computer.

```sh
curl -sS -F 'file=@sample.log' http://127.0.0.1:5050/api/analyze
```

The response has the same fields as `/api/summary`, calculated from the uploaded
file. LogLens processes the upload in memory and discards it after the request.
A successful request saves one summary. The logs and summary endpoints
continue to use the sample. Mixed files report skipped lines.
An empty file or one without any valid entries returns HTTP 400.

### GET /api/history

Read all saved summaries in descending ID order. No parameters are required.

```sh
curl -sS http://127.0.0.1:5050/api/history
```

Example after one upload of the sample file:

```json
{
  "data": {
    "count": 1,
    "history": [{
      "id": 1,
      "filename": "sample.log",
      "analyzed_at": "2026-12-22T09:30:00Z",
      "total_entries": 30,
      "info_count": 17,
      "warning_count": 4,
      "error_count": 3,
      "debug_count": 6,
      "skipped_lines": 0
    }]
  },
  "error": null
}
```

An empty history returns HTTP 200 with `count` equal to zero and `history`
equal to `[]`.

### API errors

| HTTP status | Meaning |
| --- | --- |
| 400 | Invalid parameter, filename, file count, extension, encoding or log content |
| 404 | Unknown API route |
| 405 | Unsupported HTTP method |
| 413 | Upload exceeds the file or request limits |
| 415 | Upload request did not use multipart/form-data |
| 500 | Server error, such as an unreadable sample file |

## Tests

Run `python -m unittest -v` in the activated environment to exercise the Python
parser integrations, dashboard, uploads, analytics, history and API. Each test uses a temporary database that is
removed afterwards. If Node.js is
available, run `node test_search.js` for the simulated browser tests. The
dashboard itself requires no Node.js installation.

## Continuous integration with GitHub Actions

[LogLens CI](.github/workflows/ci.yml) checks changes before and after they
reach `main`. A push directly to `main` triggers a run. Opening a pull
request targeting `main`, reopening it or pushing new commits to it also
triggers a run. A push to a feature branch alone does not.

Once the workflow is on the repository's default branch, go to **Actions →
LogLens CI → Run workflow**, select the branch and start a manual run.
Open the **test-and-build** job to see each step's output. If a step fails,
later steps are skipped. Expand the first failed step to see what went wrong.

### How to read ci.yml

| YAML section | Purpose |
| --- | --- |
| `name` | Identifies the workflow in the Actions tab. |
| `on` | Lists the automatic events and branch filters. `workflow_dispatch` enables manual runs. |
| `permissions` | Gives the workflow token read access to repository contents. No write permissions are requested. |
| `jobs.test-and-build` | Groups the checks into one job so they share the same runner and checkout. |
| `runs-on` | Selects a GitHub-hosted Ubuntu machine. The job runs independently of your Mac and Rancher Desktop. |
| `timeout-minutes` | Cancels the job if it runs longer than 15 minutes. |
| `steps` | Lists operations in order. Each step has a display name. `uses` invokes an action, `with` supplies its settings and `run` executes a shell command. |

The checkout action downloads the repository without leaving credentials
in the checkout. The Python setup action selects Python 3.12. The next steps
install `requirements.txt` and run `python -m unittest discover -v` to find
all Python tests. The Node.js setup action selects Node.js 24 for
`node test_search.js`. The JavaScript tests use built-in modules, so no
npm install is needed.

After both suites pass, `docker build --tag loglens:ci .` builds the image
from the root Dockerfile on the runner. The tag exists only on that runner.
CI does not start a container, publish an image or deploy LogLens.
