"""Integration contract only. No outbound transport or authority credentials."""

from typing import Protocol, Literal
from dataclasses import dataclass


@dataclass(frozen=True)
class Referral:
    assignment_id: int
    agency: Literal["police", "ambulance", "fire", "hospital"]
    incident_id: int
    hazards: tuple[str, ...]
    location: tuple[float, float]


class AgencyGateway(Protocol):
    def submit(self, referral: Referral, idempotency_key: str) -> str: ...
    def status(self, external_id: str) -> str: ...
    def cancel(self, external_id: str, reason: str) -> None: ...
