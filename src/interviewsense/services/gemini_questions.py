"""Google Gemini powered dynamic technical interview question generation.

Reads ``GEMINI_API_KEY`` and ``GEMINI_MODEL`` securely from Streamlit secrets
(never hardcoded, logged, or exposed). Generates structured JSON output validated
against a Pydantic schema before allowing an interview to start.

Fallback policy:
- Falls back to the fixed seeded question bank ONLY when the API key is missing
  or invalid / rejected by Gemini authentication.
- For connectivity failures, rate limits, quota exhaustion, unavailable models,
  malformed JSON, or repeated validation failures, returns a structured error so
  the UI can display an accurate message and let the user retry without silently
  substituting unrelated questions.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
MAX_GENERATION_ATTEMPTS = 3

SOURCE_LABELS = {
    "gemini": "AI-generated using Gemini.",
    "openai": "AI-generated using OpenAI.",
    "seeded_fallback": "Using built-in questions because AI services are unavailable.",
}

VALID_DIFFICULTIES = ("Beginner", "Intermediate", "Advanced")
VALID_QUESTION_TYPES = (
    "Conceptual",
    "Practical",
    "Problem-solving",
    "Coding",
    "Scenario-based",
)

# Heuristic guardrails to catch blatant difficulty mismatches.
_BEGINNER_DISALLOWED_TERMS = (
    "metaclass",
    "c3 linearization",
    "lock-free",
    "wait-free",
    "raft consensus",
    "paxos",
    "zero-copy",
    "buffer protocol",
    "descriptor protocol",
    "distributed consensus",
    "cache coherence",
    "branch prediction",
    "two-phase commit",
    "mvcc internals",
    "b-tree page split",
    "lsm tree compaction",
)
_ADVANCED_TRIVIAL_PREFIXES = (
    "what is a variable",
    "what is a loop",
    "what is a string",
    "define python",
    "define java",
    "define sql",
    "define html",
    "define css",
    "what does html stand for",
    "what does css stand for",
    "what does sql stand for",
)


# ---------------------------------------------------------------------------
# Structured Output Schema (Pydantic)
# ---------------------------------------------------------------------------


class SuggestedCriteria(BaseModel):
    """Rubric guidance describing how each evaluation dimension is judged."""

    technical_correctness_focus: str = Field(
        ...,
        min_length=5,
        description="What makes an answer technically accurate (40 pts).",
    )
    conceptual_understanding_focus: str = Field(
        ...,
        min_length=5,
        description="Core mental model or concept depth expected (25 pts).",
    )
    relevance_focus: str = Field(
        ...,
        min_length=5,
        description="Domain/skill specificity expected for relevance (15 pts).",
    )
    completeness_focus: str = Field(
        ...,
        min_length=5,
        description="Key points/examples needed for a complete answer (15 pts).",
    )
    explanation_quality_focus: str = Field(
        ...,
        min_length=5,
        description="Clarity, structure, or terminology expected (5 pts).",
    )


class GeneratedTechnicalQuestion(BaseModel):
    """Single structured technical interview question plus hidden rubric."""

    question_id: str = Field(..., min_length=2, description="Unique identifier such as Q1, Q2.")
    question: str = Field(..., min_length=15, description="Clear, interview-ready question text.")
    domain: str = Field(..., min_length=2, description="Exact requested technical domain.")
    skill: str = Field(..., min_length=2, description="Exact skill from the selected skills list.")
    difficulty: Literal["Beginner", "Intermediate", "Advanced"]
    question_type: Literal[
        "Conceptual", "Practical", "Problem-solving", "Coding", "Scenario-based"
    ]
    expected_concepts: List[str] = Field(
        ...,
        min_length=2,
        description="2 to 6 key technical concepts or terms expected in a strong answer.",
    )
    important_answer_points: List[str] = Field(
        ...,
        min_length=2,
        description="2 to 5 concrete points required for completeness.",
    )
    reference_answer: str = Field(
        ...,
        min_length=20,
        description="Hidden concise model answer used only for evaluation and post-interview review.",
    )
    common_mistakes: List[str] = Field(
        default_factory=list,
        description="Common misconceptions or mistakes to penalize during evaluation.",
    )
    suggested_evaluation_criteria: SuggestedCriteria


class TechnicalQuestionSetResponse(BaseModel):
    """Top-level structured response expected from Gemini."""

    questions: List[GeneratedTechnicalQuestion] = Field(..., min_length=1)


# ---------------------------------------------------------------------------
# Result Container
# ---------------------------------------------------------------------------


@dataclass
class GeminiGenerationResult:
    """Outcome of a technical question generation attempt across Gemini -> OpenAI -> Seeded."""

    questions: List[Dict[str, Any]] = field(default_factory=list)
    source: str = "none"  # "gemini" | "openai" | "seeded_fallback" | "none"
    model: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    fallback_used: bool = False
    fallback_allowed: bool = False
    validation_issues: List[str] = field(default_factory=list)
    attempts: int = 0
    requested_count: int = 0
    source_label: str = ""
    provider_errors: Dict[str, str] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Secure Secrets Loading & Error Sanitization
# ---------------------------------------------------------------------------


def _sanitize_error_message(message: str, api_key: str = "") -> str:
    """Ensure raw API keys or bearer tokens can never appear in logs or UI messages."""
    clean = str(message or "")
    if api_key and len(api_key) >= 6:
        clean = clean.replace(api_key, "[REDACTED]")
    clean = re.sub(r"AIza[0-9A-Za-z_\-]{20,}", "[REDACTED]", clean)
    clean = re.sub(r"sk-[0-9A-Za-z_\-]{16,}", "[REDACTED]", clean)
    clean = re.sub(r"(?i)(api[_-]?key\s*[:=]\s*)['\"]?[^\s'\",&]+", r"\1[REDACTED]", clean)
    clean = re.sub(r"(?i)(bearer\s+)[0-9A-Za-z._\-]+", r"\1[REDACTED]", clean)
    return clean.strip()


def _read_secret_value(key_name: str) -> str:
    """Read a single secret value from Streamlit secrets, then environment, safely."""
    value = ""
    try:
        import streamlit as st

        secrets = getattr(st, "secrets", None)
        if secrets is not None:
            try:
                value = str(secrets[key_name]).strip()
            except Exception:
                value = ""
    except Exception:
        value = ""

    if not value:
        value = str(os.environ.get(key_name, "")).strip()
    return value


def load_gemini_config() -> Tuple[str, str]:
    """Read ``GEMINI_API_KEY`` and ``GEMINI_MODEL`` from Streamlit secrets securely."""
    api_key = _read_secret_value("GEMINI_API_KEY")
    model = _read_secret_value("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
    return api_key, model


def load_openai_config() -> Tuple[str, str]:
    """Read ``OPENAI_API_KEY`` and ``OPENAI_MODEL`` from Streamlit secrets securely."""
    api_key = _read_secret_value("OPENAI_API_KEY")
    model = _read_secret_value("OPENAI_MODEL") or DEFAULT_OPENAI_MODEL
    return api_key, model


def _is_placeholder_api_key(api_key: str) -> bool:
    if not api_key:
        return True
    low = api_key.lower()
    return any(
        marker in low
        for marker in ("your_api_key", "your-api-key", "replace_me", "changeme", "xxx")
    )


# ---------------------------------------------------------------------------
# Prompt Building
# ---------------------------------------------------------------------------


def _difficulty_guidelines(difficulty: str) -> str:
    if difficulty == "Beginner":
        return (
            "STRICT BEGINNER LEVEL:\n"
            "- Focus strictly on fundamentals, core definitions, syntax, basic examples, and simple programs.\n"
            "- Do NOT ask about internals, metaclasses, distributed consensus, lock-free concurrency, "
            "low-level memory optimization, or complex architectural trade-offs."
        )
    if difficulty == "Advanced":
        return (
            "STRICT ADVANCED LEVEL:\n"
            "- Focus strictly on deep technical internals, complex problem-solving, scalability, "
            "optimization, edge cases, concurrency, and architectural design trade-offs.\n"
            "- Do NOT ask trivial introductory definitions such as 'what is a variable' or 'what does X stand for'."
        )
    return (
        "STRICT INTERMEDIATE LEVEL:\n"
        "- Focus on practical applications, comparisons between approaches, debugging scenarios, "
        "API/data usage, and moderately complex problem-solving.\n"
        "- Avoid overly trivial definitions and avoid hyper-specialized research-level internals."
    )


def build_gemini_prompt(
    domain: str,
    skills: List[str],
    difficulty: str,
    num_questions: int,
    *,
    validation_feedback: Optional[List[str]] = None,
) -> str:
    """Build a crisp, constraint-enforcing prompt for structured Gemini output."""
    skills_str = ", ".join(skills)
    lines = [
        f"Generate EXACTLY {num_questions} unique technical interview questions.",
        f"Technical Domain: {domain}",
        f"Selected Skills (cover all selected skills fairly; every question MUST match one exact skill below): {skills_str}",
        f"Difficulty: {difficulty}",
        "",
        _difficulty_guidelines(difficulty),
        "",
        "Mandatory rules:",
        f"1. Return EXACTLY {num_questions} items in `questions`.",
        "2. Use sequential IDs: Q1, Q2, ..., Q" + str(num_questions) + ".",
        "3. Every question text must be unique, specific, non-overlapping, and clearly tied to the domain and its assigned skill.",
        f"4. Set `domain` to exactly \"{domain}\".",
        "5. Set `skill` to an exact string from the Selected Skills list above.",
        f"6. Set `difficulty` to exactly \"{difficulty}\".",
        "7. For EVERY question, provide a complete hidden evaluation rubric: `expected_concepts` (2-6 specific terms), "
        "`important_answer_points` (2-5 concrete answer points), `reference_answer` (concise accurate model answer), "
        "`common_mistakes` (1-3 common misconceptions), and `suggested_evaluation_criteria`.",
        "8. Do NOT reveal the rubric or reference answer inside the `question` text itself.",
    ]
    if validation_feedback:
        lines.append("")
        lines.append("Fix these validation errors from the previous attempt:")
        for issue in validation_feedback[:6]:
            lines.append(f"- {issue}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Strict Output Validation
# ---------------------------------------------------------------------------


def _normalize_text(text: str) -> str:
    return re.sub(r"[^a-z0-9\s]+", " ", str(text or "").lower()).strip()


def _token_set(text: str) -> set[str]:
    stop = {
        "the", "and", "for", "with", "that", "this", "what", "how", "why",
        "explain", "describe", "difference", "between", "you", "your", "are",
        "does", "can", "from", "into", "when", "where", "which",
    }
    return {t for t in _normalize_text(text).split() if len(t) > 2 and t not in stop}


def validate_generated_questions(
    raw_questions: List[GeneratedTechnicalQuestion | Dict[str, Any]],
    *,
    domain: str,
    skills: List[str],
    difficulty: str,
    num_questions: int,
) -> Tuple[bool, List[str]]:
    """Validate count, uniqueness, domain, skill, difficulty, and hidden rubrics."""
    issues: List[str] = []
    if not isinstance(raw_questions, list):
        return False, ["Response `questions` field is not a list."]

    if len(raw_questions) != num_questions:
        issues.append(
            f"Expected exactly {num_questions} questions, received {len(raw_questions)}."
        )

    allowed_skills_map = {s.strip().lower(): s for s in skills}
    expected_domain_low = domain.strip().lower()
    seen_ids: set[str] = set()
    seen_stems: set[str] = set()
    seen_token_sets: List[set[str]] = []

    for idx, item in enumerate(raw_questions, start=1):
        data = item.model_dump() if hasattr(item, "model_dump") else dict(item or {})
        qid = str(data.get("question_id") or "").strip()
        q_text = str(data.get("question") or "").strip()
        q_domain = str(data.get("domain") or "").strip()
        q_skill = str(data.get("skill") or "").strip()
        q_diff = str(data.get("difficulty") or "").strip()
        concepts = data.get("expected_concepts") or []
        points = data.get("important_answer_points") or []
        ref_ans = str(data.get("reference_answer") or "").strip()
        criteria = data.get("suggested_evaluation_criteria") or {}

        if not qid or qid.lower() in seen_ids:
            issues.append(f"Question #{idx} has a missing or duplicate question_id.")
        seen_ids.add(qid.lower())

        norm_q = _normalize_text(q_text)
        if len(q_text) < 15 or not norm_q:
            issues.append(f"Question #{idx} text is empty or too short.")
        elif norm_q in seen_stems:
            issues.append(f"Question #{idx} duplicates an earlier question.")
        else:
            toks = _token_set(q_text)
            if toks:
                for prev_idx, prev_toks in enumerate(seen_token_sets, start=1):
                    union = toks | prev_toks
                    if union and (len(toks & prev_toks) / len(union)) >= 0.80:
                        issues.append(
                            f"Question #{idx} is too similar to question #{prev_idx}."
                        )
                        break
            seen_token_sets.append(toks)
            seen_stems.add(norm_q)

        if q_domain.lower() != expected_domain_low:
            issues.append(
                f"Question #{idx} domain '{q_domain}' does not match '{domain}'."
            )

        if allowed_skills_map and q_skill.lower() not in allowed_skills_map:
            issues.append(
                f"Question #{idx} skill '{q_skill}' is not in selected skills {skills}."
            )

        if q_diff != difficulty:
            issues.append(
                f"Question #{idx} difficulty '{q_diff}' does not match '{difficulty}'."
            )

        q_low = q_text.lower()
        if difficulty == "Beginner":
            bad_hits = [t for t in _BEGINNER_DISALLOWED_TERMS if t in q_low]
            if bad_hits:
                issues.append(
                    f"Question #{idx} appears too advanced for Beginner ({bad_hits[0]})."
                )
        elif difficulty == "Advanced":
            if any(q_low.startswith(pref) for pref in _ADVANCED_TRIVIAL_PREFIXES):
                issues.append(
                    f"Question #{idx} appears too basic for Advanced difficulty."
                )

        clean_concepts = [str(c).strip() for c in concepts if str(c).strip()]
        clean_points = [str(p).strip() for p in points if str(p).strip()]
        if len(clean_concepts) < 2:
            issues.append(f"Question #{idx} is missing expected_concepts (need >= 2).")
        if len(clean_points) < 2:
            issues.append(
                f"Question #{idx} is missing important_answer_points (need >= 2)."
            )
        if len(ref_ans) < 15:
            issues.append(f"Question #{idx} is missing a valid reference_answer.")
        if not isinstance(criteria, dict) or not any(str(v).strip() for v in criteria.values()):
            issues.append(
                f"Question #{idx} is missing suggested_evaluation_criteria."
            )

    return len(issues) == 0, issues


def normalize_gemini_question(
    item: GeneratedTechnicalQuestion | Dict[str, Any],
    *,
    idx: int,
    domain: str,
    skills: List[str],
    difficulty: str,
    model_name: str,
    source: str = "gemini",
) -> Dict[str, Any]:
    """Convert a validated AI schema object into the app's canonical question dict.

    Preserves all existing fields expected by ``technical_evaluation.py``,
    ``technical_interview.py``, ``technical_results.py``, and ``technical_report_pdf.py``
    while keeping the full rubric attached for post-answer evaluation only.
    """
    data = item.model_dump() if hasattr(item, "model_dump") else dict(item)
    allowed_skills_map = {s.strip().lower(): s for s in skills}
    raw_skill = str(data.get("skill") or "").strip()
    canonical_skill = allowed_skills_map.get(raw_skill.lower(), raw_skill)

    concepts = [str(c).strip() for c in (data.get("expected_concepts") or []) if str(c).strip()]
    points = [str(p).strip() for p in (data.get("important_answer_points") or []) if str(p).strip()]
    mistakes = [str(m).strip() for m in (data.get("common_mistakes") or []) if str(m).strip()]
    ref_answer = str(data.get("reference_answer") or "").strip()
    criteria = data.get("suggested_evaluation_criteria") or {}
    if hasattr(criteria, "model_dump"):
        criteria = criteria.model_dump()

    q_type = str(data.get("question_type") or "Conceptual").strip()
    if q_type not in VALID_QUESTION_TYPES:
        q_type = "Conceptual"

    hidden_rubric = {
        "expected_concepts": concepts,
        "important_answer_points": points,
        "reference_answer": ref_answer,
        "common_mistakes": mistakes,
        "suggested_evaluation_criteria": criteria,
        "scoring_weights": {
            "technical_correctness": 40,
            "conceptual_understanding": 25,
            "relevance": 15,
            "completeness": 15,
            "explanation_quality": 5,
        },
    }

    return {
        "question_id": str(data.get("question_id") or f"Q{idx}").strip(),
        "question": str(data.get("question") or "").strip(),
        "domain": domain,
        "skill": canonical_skill,
        "difficulty": difficulty,
        "question_type": q_type,
        # Existing evaluation compatibility fields (sourced from hidden rubric)
        "key_concepts": concepts,
        "important_points": points,
        "expected_answer": ref_answer,
        "common_mistakes": mistakes or [
            "Providing vague statements without addressing core concepts or examples."
        ],
        # Complete hidden rubric for evaluator consumption
        "evaluation_rubric": hidden_rubric,
        "source": source,
        "model": model_name,
    }


# ---------------------------------------------------------------------------
# Error Classification
# ---------------------------------------------------------------------------


def classify_provider_error(
    exc: Exception, provider: str = "Gemini", api_key: str = ""
) -> Tuple[str, str, bool]:
    """Classify a Gemini or OpenAI SDK exception safely without exposing secrets."""
    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    raw = _sanitize_error_message(str(exc), api_key=api_key)
    low = raw.lower()
    env_key = "GEMINI_API_KEY" if provider == "Gemini" else "OPENAI_API_KEY"
    env_model = "GEMINI_MODEL" if provider == "Gemini" else "OPENAI_MODEL"

    if (
        status_code in (401, 403)
        or "api_key_invalid" in low
        or "api key not valid" in low
        or "invalid api key" in low
        or "incorrect api key" in low
        or "authentication" in low
        or "permission_denied" in low
        or "unauthenticated" in low
    ):
        return (
            "invalid_api_key",
            f"The configured {provider} API key is invalid or unauthorized ({env_key}).",
            True,
        )

    if status_code == 429 or "resource_exhausted" in low or "quota" in low or "insufficient_quota" in low or "rate limit" in low:
        if ("quota" in low or "insufficient_quota" in low) and "rate" not in low:
            return (
                "quota_exceeded",
                f"{provider} API quota has been exhausted.",
                False,
            )
        return (
            "rate_limit",
            f"{provider} API rate limit reached.",
            False,
        )

    if status_code == 404 or ("model" in low and ("not found" in low or "unavailable" in low or "not supported" in low or "does not exist" in low)):
        return (
            "model_unavailable",
            f"The configured {env_model} is unavailable or unsupported.",
            False,
        )

    if (
        isinstance(exc, (ConnectionError, TimeoutError, OSError))
        or "getaddrinfo" in low
        or "connection" in low
        or "timed out" in low
        or "timeout" in low
        or "network" in low
        or "dns" in low
        or "name resolution" in low
    ):
        return (
            "network_error",
            f"Unable to reach the {provider} API due to a network error.",
            False,
        )

    if isinstance(exc, ValidationError) or "json" in low or "schema" in low:
        return (
            "invalid_json",
            f"{provider} returned an invalid structured response.",
            False,
        )

    return (
        "api_error",
        f"{provider} question generation failed.",
        False,
    )


def classify_gemini_error(exc: Exception, api_key: str = "") -> Tuple[str, str, bool]:
    """Backward-compatible wrapper for Gemini error classification."""
    return classify_provider_error(exc, provider="Gemini", api_key=api_key)


# ---------------------------------------------------------------------------
# Primary Generation Entry Point
# ---------------------------------------------------------------------------


def generate_questions_with_gemini(
    domain: str,
    skills: List[str],
    difficulty: str,
    num_questions: int,
    *,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    client: Any = None,
    max_attempts: int = MAX_GENERATION_ATTEMPTS,
) -> GeminiGenerationResult:
    """Generate and validate structured technical interview questions using Gemini.

    Parameters allow dependency injection of ``client``/``api_key``/``model`` for
    deterministic unit testing without network calls.
    """
    if difficulty not in VALID_DIFFICULTIES:
        difficulty = "Intermediate"
    clean_skills = [str(s).strip() for s in (skills or []) if str(s).strip()]
    if not domain or not clean_skills or num_questions < 1:
        return GeminiGenerationResult(
            error_code="invalid_input",
            error_message="Please select a valid domain, at least one skill, and a positive question count.",
            fallback_allowed=False,
        )

    cfg_key, cfg_model = load_gemini_config()
    active_key = api_key if api_key is not None else cfg_key
    active_model = (model or cfg_model or DEFAULT_GEMINI_MODEL).strip()

    # Check missing/placeholder API key (unless a test client was explicitly injected)
    if client is None and _is_placeholder_api_key(active_key):
        return GeminiGenerationResult(
            model=active_model,
            error_code="missing_api_key",
            error_message=(
                "GEMINI_API_KEY is not configured in .streamlit/secrets.toml."
            ),
            fallback_allowed=True,
        )

    if client is None:
        try:
            from google import genai
            from google.genai import types
        except ImportError:
            return GeminiGenerationResult(
                model=active_model,
                error_code="sdk_missing",
                error_message="The `google-genai` Python SDK is not installed. Run `pip install google-genai`.",
                fallback_allowed=False,
            )
        try:
            client = genai.Client(api_key=active_key)
        except Exception as exc:
            code, msg, allow_fb = classify_gemini_error(exc, api_key=active_key)
            return GeminiGenerationResult(
                model=active_model,
                error_code=code,
                error_message=msg,
                fallback_allowed=allow_fb,
            )
    else:
        try:
            from google.genai import types  # type: ignore[assignment]
        except ImportError:
            types = None  # Allow mocked unit tests even without SDK import

    last_issues: List[str] = []
    last_error_code = "validation_failed"
    last_error_msg = "Generated questions failed validation. Please retry."

    for attempt in range(1, max(1, max_attempts) + 1):
        prompt = build_gemini_prompt(
            domain=domain,
            skills=clean_skills,
            difficulty=difficulty,
            num_questions=num_questions,
            validation_feedback=last_issues or None,
        )

        config_kwargs: Dict[str, Any] = {
            "response_mime_type": "application/json",
            "response_schema": TechnicalQuestionSetResponse,
            "temperature": 0.4,
            "system_instruction": (
                "You are a senior technical interviewer designing fair, accurate, "
                "difficulty-appropriate interview questions with strict hidden evaluation rubrics."
            ),
        }
        gen_config = (
            types.GenerateContentConfig(**config_kwargs) if types is not None else config_kwargs
        )

        try:
            response = client.models.generate_content(
                model=active_model,
                contents=prompt,
                config=gen_config,
            )
        except Exception as exc:
            code, msg, allow_fb = classify_gemini_error(exc, api_key=active_key)
            # Do not retry auth, quota, model-not-found, or rate-limit errors.
            return GeminiGenerationResult(
                model=active_model,
                error_code=code,
                error_message=msg,
                fallback_allowed=allow_fb,
                attempts=attempt,
            )

        # Parse structured output safely
        parsed_obj = getattr(response, "parsed", None)
        if parsed_obj is not None:
            try:
                validated = (
                    parsed_obj
                    if isinstance(parsed_obj, TechnicalQuestionSetResponse)
                    else TechnicalQuestionSetResponse.model_validate(
                        parsed_obj.model_dump() if hasattr(parsed_obj, "model_dump") else parsed_obj
                    )
                )
            except ValidationError:
                last_error_code = "invalid_json"
                last_error_msg = "Gemini returned data that did not match the required schema."
                last_issues = ["Ensure every field matches the exact JSON schema."]
                continue
        else:
            raw_text = getattr(response, "text", None) or ""
            if not raw_text.strip():
                last_error_code = "invalid_json"
                last_error_msg = "Gemini returned an empty response."
                last_issues = ["Return a complete JSON object containing `questions`."]
                continue
            try:
                validated = TechnicalQuestionSetResponse.model_validate_json(raw_text)
            except Exception:
                last_error_code = "invalid_json"
                last_error_msg = "Gemini returned malformed JSON output."
                last_issues = ["Return strictly valid JSON matching the requested schema."]
                continue

        is_valid, issues = validate_generated_questions(
            validated.questions,
            domain=domain,
            skills=clean_skills,
            difficulty=difficulty,
            num_questions=num_questions,
        )
        if not is_valid:
            logger.warning(
                "Gemini validation failed on attempt %d/%d: %s",
                attempt,
                max_attempts,
                "; ".join(issues[:3]),
            )
            last_error_code = "validation_failed"
            last_error_msg = (
                "Generated questions did not pass quality validation: "
                + "; ".join(issues[:2])
            )
            last_issues = issues
            continue

        normalized = [
            normalize_gemini_question(
                q,
                idx=idx,
                domain=domain,
                skills=clean_skills,
                difficulty=difficulty,
                model_name=active_model,
            )
            for idx, q in enumerate(validated.questions, start=1)
        ]
        return GeminiGenerationResult(
            questions=normalized,
            source="gemini",
            model=active_model,
            attempts=attempt,
        )

    return GeminiGenerationResult(
        model=active_model,
        error_code=last_error_code,
        error_message=last_error_msg,
        fallback_allowed=False,
        validation_issues=last_issues,
        attempts=max(1, max_attempts),
    )


def generate_questions_with_openai(
    domain: str,
    skills: List[str],
    difficulty: str,
    num_questions: int,
    *,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    client: Any = None,
    max_attempts: int = MAX_GENERATION_ATTEMPTS,
) -> GeminiGenerationResult:
    """Generate and validate structured technical interview questions using OpenAI."""
    if difficulty not in VALID_DIFFICULTIES:
        difficulty = "Intermediate"
    clean_skills = [str(s).strip() for s in (skills or []) if str(s).strip()]
    if not domain or not clean_skills or num_questions < 1:
        return GeminiGenerationResult(
            error_code="invalid_input",
            error_message="Please select a valid domain, at least one skill, and a positive question count.",
            requested_count=num_questions,
        )

    cfg_key, cfg_model = load_openai_config()
    active_key = api_key if api_key is not None else cfg_key
    active_model = (model or cfg_model or DEFAULT_OPENAI_MODEL).strip()

    if client is None and _is_placeholder_api_key(active_key):
        return GeminiGenerationResult(
            model=active_model,
            error_code="missing_api_key",
            error_message="OPENAI_API_KEY is not configured in .streamlit/secrets.toml.",
            fallback_allowed=True,
            requested_count=num_questions,
        )

    if client is None:
        try:
            from openai import OpenAI
        except ImportError:
            return GeminiGenerationResult(
                model=active_model,
                error_code="sdk_missing",
                error_message="The `openai` Python SDK is not installed.",
                requested_count=num_questions,
            )
        try:
            client = OpenAI(api_key=active_key)
        except Exception as exc:
            code, msg, allow_fb = classify_provider_error(exc, provider="OpenAI", api_key=active_key)
            return GeminiGenerationResult(
                model=active_model,
                error_code=code,
                error_message=msg,
                fallback_allowed=allow_fb,
                requested_count=num_questions,
            )

    last_issues: List[str] = []
    last_error_code = "validation_failed"
    last_error_msg = "OpenAI generated questions failed validation."

    for attempt in range(1, max(1, max_attempts) + 1):
        prompt = build_gemini_prompt(
            domain=domain,
            skills=clean_skills,
            difficulty=difficulty,
            num_questions=num_questions,
            validation_feedback=last_issues or None,
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a senior technical interviewer designing fair, accurate, "
                    "difficulty-appropriate interview questions with strict hidden evaluation rubrics. "
                    "Respond strictly with JSON matching the requested schema."
                ),
            },
            {"role": "user", "content": prompt},
        ]

        try:
            parse_fn = getattr(getattr(getattr(client, "beta", None), "chat", None), "completions", None)
            if parse_fn is not None and hasattr(parse_fn, "parse"):
                response = parse_fn.parse(
                    model=active_model,
                    messages=messages,
                    response_format=TechnicalQuestionSetResponse,
                    temperature=0.4,
                )
            else:
                response = client.chat.completions.create(
                    model=active_model,
                    messages=messages,
                    response_format={"type": "json_object"},
                    temperature=0.4,
                )
        except Exception as exc:
            code, msg, allow_fb = classify_provider_error(exc, provider="OpenAI", api_key=active_key)
            return GeminiGenerationResult(
                model=active_model,
                error_code=code,
                error_message=msg,
                fallback_allowed=allow_fb,
                attempts=attempt,
                requested_count=num_questions,
            )

        # Parse structured output from either beta.chat.completions.parse or chat.completions.create
        validated: Optional[TechnicalQuestionSetResponse] = None
        try:
            choice0 = response.choices[0]
            msg_obj = choice0.message
            parsed_obj = getattr(msg_obj, "parsed", None)
            if parsed_obj is not None:
                validated = (
                    parsed_obj
                    if isinstance(parsed_obj, TechnicalQuestionSetResponse)
                    else TechnicalQuestionSetResponse.model_validate(
                        parsed_obj.model_dump() if hasattr(parsed_obj, "model_dump") else parsed_obj
                    )
                )
            else:
                raw_text = getattr(msg_obj, "content", None) or ""
                if not str(raw_text).strip():
                    last_error_code = "invalid_json"
                    last_error_msg = "OpenAI returned an empty response."
                    last_issues = ["Return a complete JSON object containing `questions`."]
                    continue
                validated = TechnicalQuestionSetResponse.model_validate_json(str(raw_text))
        except Exception:
            last_error_code = "invalid_json"
            last_error_msg = "OpenAI returned malformed JSON output."
            last_issues = ["Return strictly valid JSON matching the requested schema."]
            continue

        is_valid, issues = validate_generated_questions(
            validated.questions,
            domain=domain,
            skills=clean_skills,
            difficulty=difficulty,
            num_questions=num_questions,
        )
        if not is_valid:
            logger.warning(
                "OpenAI validation failed on attempt %d/%d: %s",
                attempt,
                max_attempts,
                "; ".join(issues[:3]),
            )
            last_error_code = "validation_failed"
            last_error_msg = (
                "OpenAI generated questions did not pass quality validation: "
                + "; ".join(issues[:2])
            )
            last_issues = issues
            continue

        normalized = [
            normalize_gemini_question(
                q,
                idx=idx,
                domain=domain,
                skills=clean_skills,
                difficulty=difficulty,
                model_name=active_model,
                source="openai",
            )
            for idx, q in enumerate(validated.questions, start=1)
        ]
        return GeminiGenerationResult(
            questions=normalized,
            source="openai",
            model=active_model,
            attempts=attempt,
            requested_count=num_questions,
            source_label=SOURCE_LABELS["openai"],
        )

    return GeminiGenerationResult(
        model=active_model,
        error_code=last_error_code,
        error_message=last_error_msg,
        validation_issues=last_issues,
        attempts=max(1, max_attempts),
        requested_count=num_questions,
    )


def select_strict_seeded_questions(
    domain: str,
    skills: List[str],
    difficulty: str,
    num_questions: int,
) -> List[Dict[str, Any]]:
    """Select unique seeded questions matching the EXACT requested difficulty.

    Never relaxes difficulty (e.g., never gives Advanced questions to a Beginner
    interview). Prioritizes selected skills first (round-robin), then draws from
    other skills in the same domain at the exact same difficulty if needed.
    """
    import random
    from src.interviewsense.data.technical_questions import (
        QUESTION_BANK,
        enrich_question_rubric,
    )

    if domain not in QUESTION_BANK:
        matched_domain = next(
            (d for d in QUESTION_BANK if domain.lower() in d.lower() or d.lower() in domain.lower()),
            None,
        )
        if not matched_domain:
            return []
        domain = matched_domain

    domain_data = QUESTION_BANK[domain]
    if difficulty not in VALID_DIFFICULTIES:
        difficulty = "Intermediate"

    selected_skills = [s for s in (skills or []) if s in domain_data]
    if not selected_skills:
        selected_skills = list(domain_data.keys())
    other_skills = [s for s in domain_data.keys() if s not in selected_skills]

    selected_questions: List[Dict[str, Any]] = []
    seen_norm: set[str] = set()

    def _fill_from_skills(skill_group: List[str]) -> None:
        buckets: Dict[str, List[Dict[str, Any]]] = {}
        for sk in skill_group:
            items = []
            for raw_q in domain_data.get(sk, {}).get(difficulty, []):
                item = dict(raw_q)
                item["domain"] = domain
                item["skill"] = sk
                item["difficulty"] = difficulty
                item = enrich_question_rubric(item)
                items.append(item)
            random.shuffle(items)
            buckets[sk] = items

        ordered_skills = list(skill_group)
        random.shuffle(ordered_skills)
        progressed = True
        while len(selected_questions) < num_questions and progressed:
            progressed = False
            for sk in ordered_skills:
                if len(selected_questions) >= num_questions:
                    break
                while buckets[sk]:
                    cand = buckets[sk].pop(0)
                    norm_text = _normalize_text(cand.get("question", ""))
                    if norm_text and norm_text not in seen_norm:
                        seen_norm.add(norm_text)
                        cand["question_id"] = f"S{len(selected_questions) + 1}"
                        cand["source"] = "seeded_fallback"
                        selected_questions.append(cand)
                        progressed = True
                        break

    # 1. Exact difficulty from selected skills
    _fill_from_skills(selected_skills)
    # 2. If still short, exact difficulty ONLY from sibling skills in the same domain
    if len(selected_questions) < num_questions and other_skills:
        _fill_from_skills(other_skills)

    random.shuffle(selected_questions)
    for idx, q in enumerate(selected_questions, start=1):
        q["question_id"] = f"S{idx}"
    return selected_questions


def generate_technical_questions_with_fallback(
    domain: str,
    skills: List[str],
    difficulty: str,
    num_questions: int,
    *,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    client: Any = None,
    openai_api_key: Optional[str] = None,
    openai_model: Optional[str] = None,
    openai_client: Any = None,
    max_attempts: int = MAX_GENERATION_ATTEMPTS,
) -> GeminiGenerationResult:
    """Automatic 3-level Technical Interview question generator:

    1. Google Gemini API (primary)
    2. OpenAI API (automatic backup whenever Gemini fails or returns invalid output)
    3. Existing seeded question bank at the EXACT requested difficulty (final fallback)
    """
    provider_errors: Dict[str, str] = {}

    # LEVEL 1: Google Gemini
    gemini_result = generate_questions_with_gemini(
        domain=domain,
        skills=skills,
        difficulty=difficulty,
        num_questions=num_questions,
        api_key=api_key,
        model=model,
        client=client,
        max_attempts=max_attempts,
    )
    if gemini_result.questions:
        gemini_result.requested_count = num_questions
        gemini_result.source_label = SOURCE_LABELS["gemini"]
        return gemini_result

    provider_errors["gemini"] = gemini_result.error_code or "failed"
    logger.info("Gemini unavailable (%s); attempting OpenAI fallback.", provider_errors["gemini"])

    # LEVEL 2: OpenAI
    openai_result = generate_questions_with_openai(
        domain=domain,
        skills=skills,
        difficulty=difficulty,
        num_questions=num_questions,
        api_key=openai_api_key,
        model=openai_model,
        client=openai_client,
        max_attempts=max_attempts,
    )
    if openai_result.questions:
        openai_result.requested_count = num_questions
        openai_result.source_label = SOURCE_LABELS["openai"]
        openai_result.provider_errors = provider_errors
        return openai_result

    provider_errors["openai"] = openai_result.error_code or "failed"
    logger.info("OpenAI unavailable (%s); falling back to seeded bank.", provider_errors["openai"])

    # LEVEL 3: Strict exact-difficulty seeded question bank
    seeded = select_strict_seeded_questions(
        domain=domain,
        skills=skills,
        difficulty=difficulty,
        num_questions=num_questions,
    )
    if not seeded:
        return GeminiGenerationResult(
            source="none",
            error_code="all_providers_failed",
            error_message=(
                f"Both AI providers are unavailable and the built-in question bank has no "
                f"{difficulty} questions matching {domain}."
            ),
            fallback_used=False,
            fallback_allowed=True,
            requested_count=num_questions,
            provider_errors=provider_errors,
        )

    if len(seeded) < num_questions:
        notice = (
            f"{SOURCE_LABELS['seeded_fallback']} "
            f"Found {len(seeded)} of {num_questions} matching {difficulty} questions for {domain}."
        )
    else:
        notice = SOURCE_LABELS["seeded_fallback"]

    return GeminiGenerationResult(
        questions=seeded,
        source="seeded_fallback",
        model=None,
        error_code=gemini_result.error_code,
        error_message=notice,
        fallback_used=True,
        fallback_allowed=True,
        requested_count=num_questions,
        source_label=SOURCE_LABELS["seeded_fallback"],
        provider_errors=provider_errors,
    )
