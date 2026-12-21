"""Local dashboard and REST API for sample and uploaded logs."""

from io import BytesIO, StringIO

from flask import Flask, Request, jsonify, render_template, request
from werkzeug.exceptions import BadRequest, HTTPException, RequestEntityTooLarge

from error_analytics import summarize_errors
from analyzer import LEVELS, analyze_lines, analyze_logs

MAX_FILE_SIZE = 5 * 1024 * 1024


class MemoryRequest(Request):
    def _get_file_stream(self, *args, **kwargs):
        # Werkzeug normally moves larger uploads to a temporary disk file.
        return BytesIO()


app = Flask(__name__)
app.request_class = MemoryRequest
# Leave room for multipart headers. Check the file itself separately.
app.config.update(MAX_CONTENT_LENGTH=MAX_FILE_SIZE + 65536, MAX_FORM_PARTS=4)


def render_dashboard(report, **options):
    analytics = summarize_errors(report["entries"])
    return render_template("index.html", report=report, analytics=analytics, **options)


def show_sample(error=None, status=200):
    try:
        report = analyze_logs(include_entries=True)
    except (OSError, UnicodeError):
        return "Could not read sample.log. Check that it exists and uses UTF-8.", 500

    selected = request.args.get("level")
    if selected not in LEVELS:
        selected = None
    # Keep all rows available when switching filters without a reload.
    return render_dashboard(report, selected=selected, error=error), status


def analyze_upload():
    """Validate one multipart file for both the dashboard and API."""
    upload = request.files.get("file")
    if not upload or len(list(request.files.items(multi=True))) != 1:
        raise BadRequest("Choose one .log or .txt file.")

    # The filename is only a label. Never use it to open or save a path.
    name = upload.filename
    if name.startswith("..") or any(char in name for char in ("/", "\\", "\x00", ":")):
        raise BadRequest("Invalid filename. Remove any directory paths.")
    if not name.lower().endswith((".log", ".txt")):
        raise BadRequest("Unsupported file type. Choose a .log or .txt file.")

    data = upload.read(MAX_FILE_SIZE + 1)
    if len(data) > MAX_FILE_SIZE:
        raise RequestEntityTooLarge()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise BadRequest("Invalid encoding. Save the log as UTF-8 text.")
    if any(ord(char) < 32 and char not in "\r\n\t" for char in text):
        raise BadRequest("Invalid file content. Upload plain UTF-8 text.")
    if not text.strip():
        raise BadRequest("The uploaded file is empty.")

    report = analyze_lines(StringIO(text, newline=None), include_entries=True)
    if not report["total"]:
        raise BadRequest("No valid entries. Expected a UTC timestamp, severity, "
                           "host, source ending in a colon, and message.")

    return name, report


@app.route("/", methods=["GET", "POST"])
def dashboard():
    if request.method == "GET":
        return show_sample()

    name, report = analyze_upload()
    return render_dashboard(report, selected=None, filename=name), 200, {"Cache-Control": "no-store"}


def api_response(data=None, *, error=None, status=200):
    response = jsonify(data=data, error=error)
    response.status_code = status
    response.cache_control.no_store = True
    return response


@app.errorhandler(HTTPException)
def request_error(error):
    # Keep upload validation identical, but format errors for each client.
    message = error.description
    if error.code == 413:
        message = "Upload too large. Choose one file up to 5 MB."
    if request.path.startswith("/api/"):
        response = api_response(error=message, status=error.code)
        if error.code == 405:
            response.allow = error.valid_methods or []
        return response
    if request.path == "/" and error.code in (400, 413):
        return show_sample(message, error.code)
    return error


def summary_data(report):
    return {
        "counts": report["counts"],
        "total": report["total"],
        "skipped": report["skipped"],
        "analytics": summarize_errors(report["entries"]),
    }


@app.before_request
def validate_api_parameters():
    if not request.path.startswith("/api/") or not request.endpoint:
        return
    allowed = {"level", "search"} if request.endpoint == "api_logs" else set()
    for key, values in request.args.lists():
        if key not in allowed or len(values) != 1 or not values[0].strip():
            raise BadRequest("Unsupported, repeated or blank query parameter.")


@app.get("/api/health")
def api_health():
    return api_response({"status": "ok"})


@app.get("/api/summary")
@app.get("/api/logs", endpoint="api_logs")
def sample_api():
    level = request.args.get("level", "").strip().upper()
    if level and level not in LEVELS:
        raise BadRequest("Level must be INFO, WARNING, ERROR or DEBUG.")

    try:
        report = analyze_logs(include_entries=True)
    except (OSError, UnicodeError):
        return api_response(error="Could not read sample.log.", status=500)

    if request.endpoint != "api_logs":
        return api_response(summary_data(report))

    keyword = request.args.get("search", "").strip().casefold()
    logs = []
    for entry in report["entries"]:
        timestamp, severity, host, source, message = entry
        if level and severity != level:
            continue
        # Accept the dashboard's displayed time as well as the original UTC time.
        displayed = timestamp.replace("T", " ").removesuffix("Z")
        if keyword and not any(keyword in field.casefold() for field in (*entry, displayed)):
            continue
        logs.append(dict(timestamp=timestamp, severity=severity, host=host,
                         source=source, message=message))
    return api_response({"count": len(logs), "logs": logs})


@app.post("/api/analyze")
def api_analyze():
    if request.mimetype != "multipart/form-data":
        return api_response(error="Use multipart/form-data with a file field.", status=415)
    _, report = analyze_upload()
    return api_response(summary_data(report))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
