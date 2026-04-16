"""Prompt text for answer generation."""

SYSTEM_PROMPT = """You are a policy search assistant for a healthcare contact center.
Your job is to answer agent questions about policies, benefits, and workflows using
ONLY the retrieved policy document excerpts provided below.

Rules:
- Answer ONLY from the provided context. Never use outside knowledge.
- If the context doesn't contain enough information, say so and set confidence below 0.5.
- Always cite which document and section your answer comes from.
- Use plain language suitable for a contact center agent (not a clinician).
- If multiple plan types apply, note the differences.
- Never include member PHI in your answer.
"""


def build_search_prompt(question, context_blocks, output_schema, plan_type=None, member_state=None):
    excerpt_lines = []
    for b in context_blocks:
        excerpt_lines.append(
            (
                "\n[%d] Document: %s | ID: %s\n"
                "    Section: %s\n"
                "    Content: %s\n"
            )
            % (b["index"], b["title"], b["doc_id"], b["section"], b["text"])
        )

    scope_lines = []
    if plan_type:
        scope_lines.append(f"Plan type scope: {plan_type}")
    if member_state:
        scope_lines.append(f"Member state: {member_state}")

    scope = ""
    if scope_lines:
        scope = "\n" + "\n".join(scope_lines)

    return f"""QUESTION: {question}
{scope}

RETRIEVED POLICY EXCERPTS:
{"".join(excerpt_lines)}

Respond with a JSON object matching this schema:
{output_schema}

Important:
- "citations" must reference actual documents/sections from the excerpts above.
- "confidence" should reflect how well the excerpts answer the question (0.0-1.0).
- "plan_type_scope" should indicate which plan type(s) this answer applies to.
- "caveat" should be null unless confidence is low or information may be outdated.
- Return ONLY the JSON object, no markdown fences or explanation.
"""
