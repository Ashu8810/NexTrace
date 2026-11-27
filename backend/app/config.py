import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime

from dotenv import load_dotenv

from . import PROJECT_ROOT

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")


def parse_cors_origins(value: str) -> tuple[str, ...]:
    origins = []
    for item in value.split(","):
        origin = item.strip()
        if not origin:
            continue
        try:
            parsed = urlsplit(origin)
            parsed.port
            valid = (
                parsed.scheme in ("http", "https")
                and parsed.hostname
                and not parsed.username
                and not parsed.password
                and parsed.path in ("", "/")
                and not parsed.query
                and not parsed.fragment
                and "*" not in origin
                and not any(character.isspace() for character in origin)
            )
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("CORS_ORIGINS must contain explicit HTTP(S) origins without paths or wildcards")
        normalized = f"{parsed.scheme}://{parsed.netloc.lower()}"
        if normalized not in origins:
            origins.append(normalized)
    return tuple(origins)


@dataclass(frozen=True)
class Settings:
    database_path: Path
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    reference_time: str | None = None

    def __post_init__(self):
        if self.reference_time is not None:
            try:
                parsed = datetime.fromisoformat(self.reference_time)
                if parsed.tzinfo is None or parsed.utcoffset() is None:
                    raise ValueError()
            except ValueError:
                raise ValueError("NEXTRACE_REFERENCE_TIME must be an aware ISO 8601 timestamp") from None

    @classmethod
    def from_environment(cls) -> "Settings":
        load_dotenv(BACKEND_ROOT / ".env", override=False)
        configured_path = os.getenv("NEXTRACE_DATABASE_PATH", "data/nextrace.sqlite")
        if not configured_path.strip():
            raise ValueError("NEXTRACE_DATABASE_PATH must not be empty")
        path = Path(configured_path).expanduser()
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        origins = parse_cors_origins(os.getenv("CORS_ORIGINS", ",".join(DEFAULT_CORS_ORIGINS)))
        reference = os.getenv("NEXTRACE_REFERENCE_TIME", "").strip() or None
        return cls(database_path=path.resolve(), cors_origins=origins, reference_time=reference)
