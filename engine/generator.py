import json
import logging
import re

import boto3

from config import AWS_REGION, BEDROCK_API_VERSION, MAX_TOKENS, MODEL_ID, TEMPERATURE
from engine.prompts import SYSTEM_PROMPT, build_search_prompt
from schema import PolicyResponse, SearchQuery, SearchResult

logger = logging.getLogger(__name__)


def _strip_code_fences(text: str) -> str:
    stripped = text.strip()
    if not stripped.startswith(("```", "~~~")):
        return stripped
    stripped = re.sub(r"^[`~]{3,}\w*\n?", "", stripped)  # Opening fence + optional lang tag.
    stripped = re.sub(r"\n?[`~]{3,}\s*$", "", stripped)   # Closing fence.
    return stripped.strip()


def _validate_citations(response: PolicyResponse, search_result: SearchResult) -> None:
    chunks_by_doc = {}
    for match in search_result.matches:
        c = match.chunk
        chunks_by_doc.setdefault(c.doc_id, []).append((c.title, c.section_header))

    for cite in response.citations:
        sections = chunks_by_doc.get(cite.doc_id)
        if not sections:
            raise ValueError("Model returned a citation outside the retrieved excerpts")
        # Pin title/section to chunk metadata — LLM free-text can drift.
        exact = next(((t, s) for t, s in sections if s == cite.section), sections[0])
        cite.doc_title, cite.section = exact


class PolicyAnswerer:

    def __init__(self, bedrock_client=None):
        self._bedrock = bedrock_client or boto3.client(
            "bedrock-runtime", region_name=AWS_REGION
        )

    def ask(self, query: SearchQuery, search_result: SearchResult):
        if not search_result.matches:
            logger.info("No excerpts for query_id=%s, returning stub", query.query_id)
            return PolicyResponse(
                query_id=query.query_id,
                question=query.question,
                answer="No relevant policy excerpts were found for this question.",
                citations=[],
                confidence=0.0,
                plan_type_scope="none",
                caveat="No matching documents found in the knowledge base.",
            )

        context_blocks = []
        for idx, match in enumerate(search_result.matches, 1):
            context_blocks.append(
                dict(
                    index=idx,
                    title=match.chunk.title,
                    section=match.chunk.section_header,
                    doc_id=match.chunk.doc_id,
                    text=match.chunk.text,
                )
            )

        body = {
            "anthropic_version": BEDROCK_API_VERSION,
            "max_tokens": MAX_TOKENS,
            "temperature": TEMPERATURE,
            "system": SYSTEM_PROMPT,
            "messages": [
                {
                    "role": "user",
                    "content": build_search_prompt(
                        question=query.question,
                        context_blocks=context_blocks,
                        output_schema=json.dumps(
                            PolicyResponse.model_json_schema(), indent=2
                        ),
                        plan_type=query.plan_type.value if query.plan_type else None,
                        member_state=query.member_state,
                    ),
                }
            ],
        }

        logger.debug(
            "calling llm: %s (plan=%s, %d excerpts)",
            query.question[:60],
            query.plan_type,
            len(context_blocks),
        )

        answer_text = self._call_bedrock(body)
        answer_text = _strip_code_fences(answer_text)

        try:
            response = PolicyResponse.model_validate_json(answer_text)
        except Exception:
            logger.exception(
                "Failed to parse model JSON for query_id=%s; response_prefix=%r",
                query.query_id,
                answer_text[:200],
            )
            raise
        response.query_id = query.query_id
        _validate_citations(response, search_result)
        return response

    def _call_bedrock(self, body: dict) -> str:
        resp = self._bedrock.invoke_model(
            modelId=MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(body),
        )
        payload = json.loads(resp["body"].read())
        content = payload.get("content")
        if not isinstance(content, list) or not content:
            logger.error("Model payload missing content list")
            raise ValueError("Model response missing content list")
        answer_text = content[0].get("text")
        if not isinstance(answer_text, str):
            logger.error("Model payload content missing text field")
            raise ValueError("Model response content missing text field")
        return answer_text
