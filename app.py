"""Local dashboard for sample and uploaded logs."""

from io import BytesIO, StringIO

from flask import Flask, Request, render_template, request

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


@app.errorhandler(413)
def too_large(error):
    return show_sample("Upload too large. Choose one file up to 5 MB.", 413)


@app.route("/", methods=["GET", "POST"])
def dashboard():
    if request.method == "GET":
        return show_sample()

    upload = request.files.get("file")
    if not upload or len(list(request.files.items(multi=True))) != 1:
        return show_sample("Choose one .log or .txt file.", 400)

    # The filename is only a label. Never use it to open or save a path.
    name = upload.filename
    if name.startswith("..") or any(char in name for char in ("/", "\\", "\x00", ":")):
        return show_sample("Invalid filename. Remove any directory paths.", 400)
    if not name.lower().endswith((".log", ".txt")):
        return show_sample("Unsupported file type. Choose a .log or .txt file.", 400)

    data = upload.read(MAX_FILE_SIZE + 1)
    if len(data) > MAX_FILE_SIZE:
        return too_large(None)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return show_sample("Invalid encoding. Save the log as UTF-8 text.", 400)
    if any(ord(char) < 32 and char not in "\r\n\t" for char in text):
        return show_sample("Invalid file content. Upload plain UTF-8 text.", 400)
    if not text.strip():
        return show_sample("The uploaded file is empty.", 400)

    report = analyze_lines(StringIO(text, newline=None), include_entries=True)
    if not report["total"]:
        return show_sample("No valid entries. Expected a UTC timestamp, severity, "
                           "host, source ending in a colon, and message.", 400)

    return render_dashboard(report, selected=None, filename=name), 200, {"Cache-Control": "no-store"}


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
