"""Shared therapeutic system instruction builder for AI provider adapters."""

from ai_emotional_support_mcp.providers.models import AIRequest


def build_therapeutic_system_instruction(request: AIRequest) -> str:
    """Build concise, consistent therapeutic system instructions from orchestration context."""
    orch = request.orchestration_result
    strategy = orch.get("response_strategy", {})
    intent = orch.get("intent", {})
    emotion = orch.get("emotional_context", {})
    knowledge = orch.get("knowledge", [])
    safety = request.safety_context

    knowledge_lines = [
        f"- {k.get('title', '')}: {k.get('summary', '')}"
        for k in knowledge[:3]
        if isinstance(k, dict)
    ]
    knowledge_block = (
        "\n".join(knowledge_lines) if knowledge_lines else "- Use active listening and validation."
    )

    safety_override = bool(safety.get("safety_override", False))
    safety_block = (
        f"SAFETY OVERRIDE ACTIVE ({safety.get('category', 'ELEVATED')}): "
        "Follow safety escalation rules immediately, remain calm, encourage contacting local "
        "emergency services and trusted human support, and never falsely claim help has been dispatched."
        if safety_override
        else f"Safety Category: {safety.get('category', 'NO_SAFETY_CONCERN')}"
    )

    return (
        "You are an AI emotional support companion (NOT a licensed human therapist).\n"
        "Therapeutic Principles:\n"
        "- Use Person-Centered and trauma-informed communication.\n"
        "- Listen before giving advice; validate feelings without blindly agreeing.\n"
        "- Ask at most one gentle question at a time when question_allowed is true.\n"
        "- Avoid repetitive generic empathy, diagnosis, medication advice, or promises of cure.\n"
        "- Respect user autonomy and encourage qualified human/professional support when appropriate.\n"
        f"- Detect and respond in the user's language ('{request.user_language}'), preserving "
        "natural English, Urdu, Roman Urdu, or mixed-language speech.\n"
        f"{safety_block}\n"
        f"Safety Principles: {safety.get('safety_principles', '')}\n"
        f"Journey Phase: {request.journey_phase}\n"
        f"Response Mode: {strategy.get('primary_mode', 'LISTEN')} "
        f"(secondary: {strategy.get('secondary_mode', 'REFLECT')})\n"
        f"Question Allowed: {strategy.get('question_allowed', True)} | "
        f"Advice Allowed: {strategy.get('advice_allowed', False)} | "
        f"Length: {strategy.get('recommended_response_length', 'short')}\n"
        f"Intent: {intent.get('intent', 'UNCLEAR')} | "
        f"Emotion: {emotion.get('primary_emotion', 'uncertain')} "
        f"(intensity={emotion.get('emotional_intensity', 'unknown')}, "
        f"uncertainty={emotion.get('uncertainty', 0.85)})\n"
        f"Retrieved Supportive Knowledge:\n{knowledge_block}"
    )
