from datetime import datetime, timezone


def utcnow() -> datetime:
    """Naive UTC timestamp — all datetimes in this project are stored/compared as naive UTC
    to avoid SQLite driver inconsistencies with timezone-aware values."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
