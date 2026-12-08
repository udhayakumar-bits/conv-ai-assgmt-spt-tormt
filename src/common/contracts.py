from typing import TypedDict, Any, Literal


# --------------------------------
# Backend Request
# --------------------------------

class BackendRequest(TypedDict):
    """
    Request sent from chatbot to scheduling backend.
    """

    intent: str
    entities: dict[str, Any]


# --------------------------------
# Backend Response
# --------------------------------

class BackendResponse(TypedDict):
    """
    Standard response returned by the backend.

    Supported statuses:
    - success
    - conflict
    - error
    - not_found
    - invalid
    """

    status: Literal[
        "success",
        "conflict",
        "error",
        "not_found",
        "invalid"
    ]

    message: str
    data: dict[str, Any]