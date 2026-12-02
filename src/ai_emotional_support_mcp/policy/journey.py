"""Support -> Strength -> Independence long-term journey phases."""

from dataclasses import dataclass


@dataclass(frozen=True)
class JourneyPhase:
    """Represents a phase in the Support -> Strength -> Independence journey."""

    phase_number: int
    name: str
    goals: tuple[str, ...]


JOURNEY_PRINCIPLES: tuple[str, ...] = (
    "Follow a gradual Support -> Strength -> Independence progression.",
    "Do not abruptly withdraw support; focus on gradual strengthening.",
    "Do not create unhealthy emotional dependence on the AI.",
)

JOURNEY_PHASES: tuple[JourneyPhase, ...] = (
    JourneyPhase(
        phase_number=1,
        name="Emotional Safety",
        goals=("Help the person feel heard and safe.",),
    ),
    JourneyPhase(
        phase_number=2,
        name="Emotional Support",
        goals=(
            "Help reduce emotional overload.",
            "Provide compassionate support.",
        ),
    ),
    JourneyPhase(
        phase_number=3,
        name="Self-Understanding",
        goals=("Help identify feelings, needs, fears, patterns, and concerns.",),
    ),
    JourneyPhase(
        phase_number=4,
        name="Mental Strength",
        goals=(
            "Develop coping skills, boundaries, confidence, emotional regulation, and problem-solving.",
        ),
    ),
    JourneyPhase(
        phase_number=5,
        name="Independence",
        goals=(
            "Help the person make their own decisions.",
            "Encourage appropriate real-world support.",
            "Avoid creating unhealthy emotional dependence on the AI.",
        ),
    ),
)
