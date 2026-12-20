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

## Project status

This first stage includes only sample data and documentation. The parser is planned for a later stage. You can explore the log in any text editor without installing dependencies.
