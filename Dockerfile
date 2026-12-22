FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LOGLENS_DATABASE=/app/data/loglens.sqlite3

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

# Only the history directory needs to be writable by the application.
RUN groupadd --gid 10001 loglens \
    && useradd --uid 10001 --gid loglens --no-create-home --shell /usr/sbin/nologin loglens \
    && install -d -o loglens -g loglens -m 0750 /app/data

COPY app.py analyzer.py database.py error_analytics.py sample.log ./
COPY templates/ ./templates/
COPY static/ ./static/

USER loglens
EXPOSE 5050

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:5050/api/health', timeout=3).close()"]

CMD ["python", "-m", "flask", "--app", "app:app", "--no-debug", "run", "--host=0.0.0.0", "--port=5050", "--no-reload", "--no-debugger"]
