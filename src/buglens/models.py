from __future__ import annotations

from dataclasses import dataclass, field


class Refusal(ValueError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


@dataclass
class Event:
    at: float
    kind: str
    text: str
    target: str = ""
    value: str = ""
    status: str = ""

    @property
    def stamp(self) -> str:
        total = int(round(self.at))
        return f"{total // 60:02d}:{total % 60:02d}"


@dataclass
class Recording:
    events: list[Event]
    title: str = ""
    reporter: str = ""
    expected: str = ""
    actual: str = ""
    frequency: str = ""
    workaround: str = ""
    environment: dict[str, str] = field(default_factory=dict)
    existing: list[dict] = field(default_factory=list)
    duration: float = 0.0


@dataclass
class Step:
    number: int
    at: float
    action: str
    detail: str
    evidence: str

    @property
    def stamp(self) -> str:
        total = int(round(self.at))
        return f"{total // 60:02d}:{total % 60:02d}"


@dataclass
class Duplicate:
    issue_id: str
    title: str
    score: float
    verdict: str
    shared: list[str]


@dataclass
class Report:
    title: str
    summary: str
    area: str
    severity: str
    severity_score: int
    severity_reasons: list[str]
    priority: str
    priority_reason: str
    steps: list[Step]
    expected: str
    actual: str
    environment: dict[str, str]
    timeline: list[Event]
    duplicates: list[Duplicate]
    checklist: list[dict]
    completeness: int
    redactions: int
    labels: list[str]
    frequency: str = ""
    workaround: str = ""
