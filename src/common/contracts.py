from typing import TypedDict, Any


# --------------------------------
# Backend Request
# --------------------------------

class BackendRequest(TypedDict):
    intent: str
    entities: dict[str, Any]


# --------------------------------
# Backend Response
# --------------------------------

class BackendResponse(TypedDict):
    status: str
    message: str
    data: dict[str, Any]