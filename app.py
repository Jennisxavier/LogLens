"""Local dashboard for the synthetic sample log."""

from flask import Flask, render_template, request

from analyzer import LEVELS, analyze_logs

app = Flask(__name__)


@app.get("/")
def dashboard():
    try:
        report = analyze_logs(include_entries=True)
    except (OSError, UnicodeError):
        return "Could not read sample.log. Check that it exists and uses UTF-8.", 500

    # Filter only the table. Summary numbers always describe the whole file.
    selected = request.args.get("level")
    if selected not in LEVELS:
        selected = None
    rows = [entry for entry in report["entries"] if not selected or entry[1] == selected]
    return render_template("index.html", report=report, rows=rows, selected=selected)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
