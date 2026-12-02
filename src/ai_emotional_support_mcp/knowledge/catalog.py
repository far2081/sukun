"""Curated, original, non-copyrighted therapeutic knowledge catalog."""

from ai_emotional_support_mcp.knowledge.schema import KnowledgeResourceMetadata

_ORG = "AI Emotional Support MCP Project"
_LICENSE = "CC0-1.0"

CURATED_KNOWLEDGE_CATALOG: tuple[KnowledgeResourceMetadata, ...] = (
    KnowledgeResourceMetadata(
        id="active-listening",
        title="Active Listening in Emotional Support",
        author_or_organization=_ORG,
        topic="active listening",
        approach="Active Listening",
        source_url="support://knowledge/item/active-listening",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Focuses on attentive, "
            "non-interruptive presence, noticing emotional cues, and allowing the person "
            "to express themselves at their own pace before offering suggestions."
        ),
        evidence_level="established_practice",
        applicable_situations=("emotional_sharing", "feeling_unheard", "initial_check_in"),
    ),
    KnowledgeResourceMetadata(
        id="empathic-reflection",
        title="Empathic Reflection",
        author_or_organization=_ORG,
        topic="empathic reflection",
        approach="Empathic Reflection",
        source_url="support://knowledge/item/empathic-reflection",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Mirrors back core "
            "feelings and personal meaning in natural, non-robotic language so the speaker "
            "feels understood without feeling analyzed."
        ),
        evidence_level="established_practice",
        applicable_situations=("complex_emotions", "ambivalence", "distress"),
    ),
    KnowledgeResourceMetadata(
        id="emotional-validation",
        title="Emotional Validation",
        author_or_organization=_ORG,
        topic="emotional validation",
        approach="Emotional Validation",
        source_url="support://knowledge/item/emotional-validation",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Acknowledges that an "
            "emotional reaction makes sense given the person's context, without automatically "
            "agreeing with every factual belief or judgment."
        ),
        evidence_level="established_practice",
        applicable_situations=("shame", "self_doubt", "emotional_overload"),
    ),
    KnowledgeResourceMetadata(
        id="person-centered-support",
        title="Person-Centered Support",
        author_or_organization=_ORG,
        topic="person-centered support",
        approach="Person-Centered Therapy",
        source_url="support://knowledge/item/person-centered-support",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Centers warmth, "
            "respect, and user autonomy, trusting the person's own capacity for insight "
            "and decision-making rather than directing their life choices."
        ),
        evidence_level="established_practice",
        applicable_situations=("decision_making", "personal_growth", "general_support"),
    ),
    KnowledgeResourceMetadata(
        id="stress-management",
        title="Stress Management Fundamentals",
        author_or_organization=_ORG,
        topic="stress management",
        approach="Stress Management",
        source_url="support://knowledge/item/stress-management",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Encourages pacing, "
            "identifying controllable vs. uncontrollable stressors, and small restorative "
            "breaks to reduce cumulative overwhelm."
        ),
        evidence_level="established_practice",
        applicable_situations=("work_stress", "burnout", "daily_overwhelm"),
    ),
    KnowledgeResourceMetadata(
        id="grief-support",
        title="Compassionate Grief Support",
        author_or_organization=_ORG,
        topic="grief support",
        approach="Grief Support",
        source_url="support://knowledge/item/grief-support",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Holds gentle, unhurried "
            "space for loss and mourning, avoiding clichés or pressure to 'move on' quickly."
        ),
        evidence_level="established_practice",
        applicable_situations=("bereavement", "loss", "major_life_transition"),
    ),
    KnowledgeResourceMetadata(
        id="anxiety-stress-coping",
        title="Anxiety and Stress Coping",
        author_or_organization=_ORG,
        topic="anxiety/stress coping",
        approach="CBT-Informed Supportive Techniques",
        source_url="support://knowledge/item/anxiety-stress-coping",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Offers calm pacing, "
            "breath-focused settling, and gentle perspective-checking when worry spirals."
        ),
        evidence_level="evidence_informed",
        applicable_situations=("worry", "rumination", "anticipatory_stress"),
    ),
    KnowledgeResourceMetadata(
        id="self-esteem",
        title="Self-Esteem and Agency Support",
        author_or_organization=_ORG,
        topic="self-esteem",
        approach="Self-Esteem Support",
        source_url="support://knowledge/item/self-esteem",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Helps notice harsh "
            "inner criticism, recognize personal strengths, and build realistic self-trust "
            "without hollow flattery."
        ),
        evidence_level="evidence_informed",
        applicable_situations=("self_criticism", "low_confidence", "imposter_feelings"),
    ),
    KnowledgeResourceMetadata(
        id="relationship-conflict",
        title="Navigating Relationship Conflict",
        author_or_organization=_ORG,
        topic="relationship conflict",
        approach="Conflict and Relationship Support",
        source_url="support://knowledge/item/relationship-conflict",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Supports clarifying "
            "unmet needs, using non-defensive communication, and reflecting on perspectives "
            "in interpersonal disagreements."
        ),
        evidence_level="evidence_informed",
        applicable_situations=("interpersonal_conflict", "family_tension", "miscommunication"),
    ),
    KnowledgeResourceMetadata(
        id="boundaries",
        title="Healthy Personal Boundaries",
        author_or_organization=_ORG,
        topic="boundaries",
        approach="Interpersonal Support",
        source_url="support://knowledge/item/boundaries",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Helps identify "
            "personal limits and practice clear, respectful boundary statements without "
            "guilt or aggression."
        ),
        evidence_level="evidence_informed",
        applicable_situations=("overcommitment", "people_pleasing", "relationship_strain"),
    ),
    KnowledgeResourceMetadata(
        id="emotional-regulation",
        title="Emotional Regulation Skills",
        author_or_organization=_ORG,
        topic="emotional regulation",
        approach="DBT-Informed Emotional Regulation Skills",
        source_url="support://knowledge/item/emotional-regulation",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Focuses on naming "
            "intense emotions, riding emotional waves without impulsive action, and "
            "selecting steady self-soothing steps."
        ),
        evidence_level="evidence_informed",
        applicable_situations=("emotional_intensity", "frustration", "mood_swings"),
    ),
    KnowledgeResourceMetadata(
        id="grounding",
        title="Present-Moment Grounding Techniques",
        author_or_organization=_ORG,
        topic="grounding",
        approach="ACT-Informed Techniques",
        source_url="support://knowledge/item/grounding",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Uses simple sensory "
            "awareness and slow breathing to help a person reconnect with physical safety "
            "in the present moment."
        ),
        evidence_level="established_practice",
        applicable_situations=("acute_overwhelm", "panic_feelings", "dissociation_like_stress"),
    ),
    KnowledgeResourceMetadata(
        id="problem-solving",
        title="Collaborative Problem-Solving",
        author_or_organization=_ORG,
        topic="problem-solving",
        approach="CBT-Informed Supportive Techniques",
        source_url="support://knowledge/item/problem-solving",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Used only after "
            "listening or with user permission; breaks a manageable challenge into small, "
            "user-chosen next steps."
        ),
        evidence_level="established_practice",
        applicable_situations=("practical_dilemma", "stuck_decisions", "action_planning"),
    ),
    KnowledgeResourceMetadata(
        id="self-compassion",
        title="Self-Compassion Practice",
        author_or_organization=_ORG,
        topic="self-compassion",
        approach="Compassion-Focused Approaches",
        source_url="support://knowledge/item/self-compassion",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Encourages treating "
            "oneself with the same steadiness and kindness offered to a close friend during "
            "setbacks or pain."
        ),
        evidence_level="evidence_informed",
        applicable_situations=("guilt", "shame", "personal_failure"),
    ),
    KnowledgeResourceMetadata(
        id="trauma-informed-communication",
        title="Trauma-Informed Supportive Communication",
        author_or_organization=_ORG,
        topic="trauma-informed communication",
        approach="Trauma-Informed Principles",
        source_url="support://knowledge/item/trauma-informed-communication",
        license=_LICENSE,
        summary=(
            "Supportive guidance only (not diagnosis or treatment): Prioritizes felt "
            "safety, transparency, choice, and pacing, avoiding probing questions or "
            "pressuring disclosure."
        ),
        evidence_level="established_practice",
        applicable_situations=("past_trauma_mention", "hypervigilance", "safety_sensitivity"),
    ),
)
