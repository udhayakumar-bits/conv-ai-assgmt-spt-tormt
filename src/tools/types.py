from dataclasses import dataclass, field
from enum import Enum
from typing import TypedDict, Any


# --------------------------------
# Tool result
# --------------------------------

class Status(str, Enum):
    """
    Every tool result carries exactly one of these statuses.

    - SUCCESS: the action happened
    - FAILED: the action did not happen (validation, conflict, not found)
    - PENDING_CONFIRMATION: waiting for the user's explicit "yes"
    - SIMULATED: nothing was written, shown as a preview only
    """

    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    PENDING_CONFIRMATION = "PENDING_CONFIRMATION"
    SIMULATED = "SIMULATED"


@dataclass
class ToolResult:
    """
    Standard result returned by every tool in src/tools.
    """

    status: Status
    message: str
    data: dict[str, Any] | list | None = field(default=None)

    @classmethod
    def success(cls, message, data=None):
        return cls(Status.SUCCESS, message, data)

    @classmethod
    def failed(cls, message, data=None):
        return cls(Status.FAILED, message, data)

    @property
    def ok(self) -> bool:
        return self.status == Status.SUCCESS


# --------------------------------
# Dialogue -> tools request
# --------------------------------

class BackendRequest(TypedDict):
    """
    Request sent from the dialogue layer to the tools.
    """

    intent: str
    entities: dict[str, Any]
