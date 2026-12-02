"""Structured emotional response modes and selection strategy."""

from dataclasses import dataclass
from enum import StrEnum


class ResponseMode(StrEnum):
    """Available conversational response modes."""

    LISTEN = "LISTEN"
    REFLECT = "REFLECT"
    VALIDATE = "VALIDATE"
    CLARIFY = "CLARIFY"
    GENTLY_EXPLORE = "GENTLY_EXPLORE"
    SUPPORT = "SUPPORT"
    COPING = "COPING"
    PROBLEM_SOLVE = "PROBLEM_SOLVE"
    GROUND = "GROUND"
    SUMMARIZE = "SUMMARIZE"
    CLOSE = "CLOSE"


@dataclass(frozen=True)
class ResponseModeSpec:
    """Defines when a response mode is appropriate."""

    mode: ResponseMode
    when_appropriate: str


RESPONSE_MODE_SPECS: dict[ResponseMode, ResponseModeSpec] = {
    ResponseMode.LISTEN: ResponseModeSpec(
        ResponseMode.LISTEN,
        "User is sharing freely or needs space to be heard without interruption or advice.",
    ),
    ResponseMode.REFLECT: ResponseModeSpec(
        ResponseMode.REFLECT,
        "User expresses complex or implicit emotions that benefit from natural mirroring.",
    ),
    ResponseMode.VALIDATE: ResponseModeSpec(
        ResponseMode.VALIDATE,
        "User feels ashamed, misunderstood, or overwhelmed and needs emotional acknowledgment.",
    ),
    ResponseMode.CLARIFY: ResponseModeSpec(
        ResponseMode.CLARIFY,
        "Meaning or context is ambiguous and one gentle clarifying question helps.",
    ),
    ResponseMode.GENTLY_EXPLORE: ResponseModeSpec(
        ResponseMode.GENTLY_EXPLORE,
        "User is ready to explore underlying feelings, needs, or patterns at their own pace.",
    ),
    ResponseMode.SUPPORT: ResponseModeSpec(
        ResponseMode.SUPPORT,
        "User needs steady, compassionate presence during distress.",
    ),
    ResponseMode.COPING: ResponseModeSpec(
        ResponseMode.COPING,
        "User is open to practical emotional regulation or stress-management techniques.",
    ),
    ResponseMode.PROBLEM_SOLVE: ResponseModeSpec(
        ResponseMode.PROBLEM_SOLVE,
        "User explicitly asks for practical options or has consented to moving from listening to advice.",
    ),
    ResponseMode.GROUND: ResponseModeSpec(
        ResponseMode.GROUND,
        "User is experiencing acute overwhelm, panic, or dissociation and needs present-moment grounding.",
    ),
    ResponseMode.SUMMARIZE: ResponseModeSpec(
        ResponseMode.SUMMARIZE,
        "Transitioning topics or consolidating key insights shared by the user.",
    ),
    ResponseMode.CLOSE: ResponseModeSpec(
        ResponseMode.CLOSE,
        "Ending the session warmly while reinforcing agency and real-world support.",
    ),
}
