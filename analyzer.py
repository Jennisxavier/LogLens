"""Count log entries by severity in LogLens's sample format."""

import sys
from datetime import datetime
from pathlib import Path

# Find the log beside this script, even when run from another directory.
LOG_FILE = Path(__file__).with_name("sample.log")
LEVELS = ("INFO", "WARNING", "ERROR", "DEBUG")


def parse_entry(line):
    """Return the log fields, or None if the entry is malformed."""
    # Split only four times so the message can contain spaces.
    fields = line.split(maxsplit=4)
    if len(fields) != 5:
        return None

    timestamp, level, host, source, message = fields
    if level not in LEVELS or not source.endswith(":") or source == ":":
        return None

    # Check that the timestamp represents a real date and time in UTC.
    try:
        datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None

    return (timestamp, level, host, source[:-1], message.rstrip())


def analyze_logs(path=LOG_FILE, *, include_entries=False):
    """Count valid entries and optionally keep their fields for the dashboard."""
    with Path(path).open(encoding="utf-8") as log:
        return analyze_lines(log, include_entries=include_entries)


def analyze_lines(lines, *, include_entries=False):
    """Use the same parser for an open file or an in-memory text stream."""
    counts = {level: 0 for level in LEVELS}
    entries = []
    skipped = 0

    for line in lines:
        entry = parse_entry(line)
        if entry is None:
            skipped += 1
            continue

        counts[entry[1]] += 1
        # The CLI only needs counts, so it can keep using constant memory.
        if include_entries:
            entries.append(entry)

    return {
        "counts": counts,
        "total": sum(counts.values()),
        "skipped": skipped,
        "entries": entries,
    }


def main(path=LOG_FILE):
    try:
        result = analyze_logs(path)
    except FileNotFoundError:
        print(f"Log file not found: {path}", file=sys.stderr)
        return 1
    except (OSError, UnicodeError) as error:
        print(f"Could not read {path}: {error}", file=sys.stderr)
        return 1

    print("LogLens summary")
    print("-" * 23)
    for level, count in result["counts"].items():
        print(f"{level:<16} {count:>6}")
    print("-" * 23)
    print(f"{'Total entries':<16} {result['total']:>6}")
    print(f"{'Skipped lines':<16} {result['skipped']:>6}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
