"""Sources with answers that were prepared, so that drafting works without an AI service.

Only the AI's answers are prepared. The checks in drafting.py run on them as on any other.
"""

from functools import cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class Sample(BaseModel):
    id: str
    name: str
    audience: str
    source: str
    notes: list[str]  # What the editor can ask for: the first after round 1, and so on.
    answers: dict[str, dict[str, Any]]  # For each step, such as "1.2 write"


@cache
def read_samples() -> list[Sample]:
    folder = Path(__file__).parent
    return [Sample.model_validate_json(file.read_text()) for file in sorted(folder.glob("*.json"))]


def find_sample(id: str) -> Sample | None:
    """None if a lesson was drafted from an example that a newer copy of the app doesn't have."""
    return next((sample for sample in read_samples() if sample.id == id), None)
