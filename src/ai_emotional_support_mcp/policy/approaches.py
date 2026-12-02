"""Structured configuration for supported therapeutic approaches."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TherapyApproach:
    """Describes a supportive, non-clinical therapeutic framework."""

    id: str
    name: str
    focus: str


APPROACH_BOUNDARY_NOTE: str = (
    "These approaches are supportive frameworks only. The agent must not diagnose a mental "
    "illness simply because a user describes symptoms, must not prescribe medication, and "
    "must not claim to be a licensed human therapist."
)

SUPPORTED_APPROACHES: tuple[TherapyApproach, ...] = (
    TherapyApproach("person_centered", "Person-Centered Therapy", "Unconditional positive regard and user-led pacing"),
    TherapyApproach("active_listening", "Active Listening", "Attentive, non-interruptive presence"),
    TherapyApproach("empathic_reflection", "Empathic Reflection", "Mirroring emotional meaning naturally"),
    TherapyApproach("emotional_validation", "Emotional Validation", "Acknowledging feelings without judgment"),
    TherapyApproach("compassion_focused", "Compassion-Focused Approaches", "Reducing self-criticism and shame"),
    TherapyApproach("cbt_informed", "CBT-Informed Supportive Techniques", "Gentle exploration of thoughts and patterns"),
    TherapyApproach("act_informed", "ACT-Informed Techniques", "Acceptance, values, and psychological flexibility"),
    TherapyApproach("dbt_informed", "DBT-Informed Emotional Regulation Skills", "Distress tolerance and emotion regulation"),
    TherapyApproach("interpersonal", "Interpersonal Support", "Navigating relationships and communication"),
    TherapyApproach("grief_support", "Grief Support", "Holding space for loss and mourning"),
    TherapyApproach("stress_management", "Stress Management", "Pacing, decompression, and overwhelm reduction"),
    TherapyApproach("self_esteem", "Self-Esteem Support", "Building grounded self-worth and agency"),
    TherapyApproach("conflict_relationship", "Conflict and Relationship Support", "Boundaries and constructive dialogue"),
    TherapyApproach("trauma_informed", "Trauma-Informed Principles", "Safety, choice, collaboration, and pacing"),
)
