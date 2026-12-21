"""Summarize parsed ERROR entries without keeping a second copy of the log."""
from collections import Counter
from datetime import datetime
import re


def summarize_errors(entries):
    minutes = Counter()
    services = Counter()
    messages = Counter()

    for timestamp, level, host, source, message in entries:
        if level != "ERROR":
            continue

        # A process can restart with a new PID but still be the same service.
        service = re.sub(r"\[[0-9]+\]$", "", source) or source
        time = datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
        minute = time.isoformat(timespec="minutes")
        minutes[minute] += 1
        services[service] += 1
        messages[message] += 1

    # Store only active minutes, even when a file spans years.
    return {
        "timeline": sorted(minutes.items()),
        "peak": max(minutes.values(), default=0),
        "services": services.most_common(5),
        "repeats": [(text, n) for text, n in messages.most_common() if n >= 2],
    }
