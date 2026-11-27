"""NexTrack FastAPI adapter for the backward-compatible nextrace package."""

import sys
from pathlib import Path

# Uvicorn runs from backend/, while the shared package lives at the repo root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
