"""Automated tests for Google Gemini dynamic Technical Interview question generation.

Covers:
1. Beginner / Intermediate / Advanced structured output & strict validation
2. Selected skills coverage and domain match across Java, Python, DBMS, etc.
3. Exact requested question count and duplicate/near-duplicate rejection
4. Retry on malformed JSON or validation failure
5. Hidden evaluation rubric integration with ``evaluate_technical_answer``
6. Secret redaction (API key never leaks in error messages)
7. Error classification (missing/invalid key vs rate limit, quota, model unavailable, network)
8. Explicit fallback policy: seeded fallback ONLY when API key is missing/invalid
9. Non-key API failures do NOT silently substitute seeded questions
10. Session persistence: reruns do not regenerate questions
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.interviewsense.analysis.technical_evaluation import evaluate_technical_answer
from src.interviewsense.services.gemini_questions import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_OPENAI_MODEL,
    SOURCE_LABELS,
    TechnicalQuestionSetResponse,
    _sanitize_error_message,
    classify_gemini_error,
    classify_provider_error,
    generate_questions_with_gemini,
    generate_questions_with_openai,
    generate_technical_questions_with_fallback,
    load_gemini_config,
    load_openai_config,
    select_strict_seeded_questions,
    validate_generated_questions,
)


def _sample_q(
    idx: int,
    *,
    domain: str = "Python Programming",
    skill: str = "Python Basics",
    difficulty: str = "Beginner",
    question: str | None = None,
    q_type: str = "Conceptual",
    concepts: list[str] | None = None,
    points: list[str] | None = None,
    ref_answer: str = "A clear, accurate model answer explaining the core concept and a brief example.",
) -> dict:
    return {
        "question_id": f"Q{idx}",
        "question": question
        or f"Explain core aspect #{idx} of {skill} in {domain} with a simple practical example.",
        "domain": domain,
        "skill": skill,
        "difficulty": difficulty,
        "question_type": q_type,
        "expected_concepts": concepts or [skill.lower(), "syntax", "example"],
        "important_answer_points": points
        or [f"Defines {skill} clearly", "Provides a concrete example"],
        "reference_answer": ref_answer,
        "common_mistakes": ["Confusing definitions without giving an example."],
        "suggested_evaluation_criteria": {
            "technical_correctness_focus": "Accurate core technical facts.",
            "conceptual_understanding_focus": "Demonstrates clear mental model.",
            "relevance_focus": f"Directly addresses {skill} in {domain}.",
            "completeness_focus": "Includes definition and example.",
            "explanation_quality_focus": "Clear, structured phrasing.",
        },
    }


class _FakeModels:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


class _FakeClient:
    def __init__(self, responses):
        self.models = _FakeModels(responses)


class _FakeAPIError(Exception):
    def __init__(self, message: str, code: int):
        super().__init__(message)
        self.code = code


class TestGeminiQuestionGeneration(unittest.TestCase):
    def test_01_beginner_intermediate_advanced_and_domains(self):
        distinct_prompts = {
            "Java Programming": [
                "How do primitive data types differ from reference types in Java memory handling?",
                "What is the purpose of a constructor and method overloading inside a Java class?",
                "Explain how encapsulation protects object fields using getters and setters in Java.",
            ],
            "Python Programming": [
                "How does Python resolve attribute lookups during multiple inheritance via MRO?",
                "Compare regular instance methods, classmethods, and staticmethods for factory patterns.",
                "How do closures let helper functions retain state across repeated module calls?",
                "When should you prefer composition over subclassing when structuring Python services?",
                "How do you debug circular imports across multi-file Python packages cleanly?",
            ],
            "DBMS": [
                "Analyze write amplification trade-offs between B-Tree secondary indexes and LSM structures.",
                "How does Snapshot Isolation prevent phantom reads differently from Serializable locking?",
                "Design a composite index strategy for range filters paired with high-cardinality equality predicates.",
            ],
        }
        cases = [
            ("Java Programming", ["Core Java", "OOP in Java"], "Beginner", 3),
            ("Python Programming", ["OOP in Python", "Functions and Modules"], "Intermediate", 5),
            ("DBMS", ["Indexing", "Transactions"], "Advanced", 3),
        ]
        for domain, skills, diff, count in cases:
            prompts = distinct_prompts[domain]
            payload = {
                "questions": [
                    _sample_q(
                        i + 1,
                        domain=domain,
                        skill=skills[i % len(skills)],
                        difficulty=diff,
                        question=prompts[i],
                    )
                    for i in range(count)
                ]
            }
            fake = _FakeClient(
                [SimpleNamespace(parsed=TechnicalQuestionSetResponse.model_validate(payload), text=json.dumps(payload))]
            )
            res = generate_questions_with_gemini(
                domain=domain,
                skills=skills,
                difficulty=diff,
                num_questions=count,
                model="gemini-3.5-flash-lite",
                client=fake,
            )
            self.assertEqual(res.source, "gemini")
            self.assertEqual(res.model, "gemini-3.5-flash-lite")
            self.assertEqual(len(res.questions), count)
            self.assertEqual(res.attempts, 1)
            for q in res.questions:
                self.assertEqual(q["domain"], domain)
                self.assertIn(q["skill"], skills)
                self.assertEqual(q["difficulty"], diff)
                self.assertIn("evaluation_rubric", q)
                self.assertEqual(q["source"], "gemini")

    def test_02_validation_rejects_wrong_count_duplicates_and_difficulty_mismatch(self):
        # Wrong count
        ok, issues = validate_generated_questions(
            [_sample_q(1)],
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=3,
        )
        self.assertFalse(ok)
        self.assertTrue(any("Expected exactly 3" in m for m in issues))

        # Duplicate question text
        dup_q = _sample_q(1, question="What is a Python dictionary and how do you access its keys?")
        dup_q2 = _sample_q(2, question="What is a Python dictionary and how do you access its keys?")
        ok, issues = validate_generated_questions(
            [dup_q, dup_q2],
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=2,
        )
        self.assertFalse(ok)
        self.assertTrue(any("duplicate" in m.lower() or "similar" in m.lower() for m in issues))

        # Beginner prompt containing Advanced-only term
        too_adv = _sample_q(
            1,
            difficulty="Beginner",
            question="Explain how Python metaclass creation works with C3 linearization internals.",
        )
        ok, issues = validate_generated_questions(
            [too_adv],
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=1,
        )
        self.assertFalse(ok)
        self.assertTrue(any("too advanced" in m.lower() for m in issues))

        # Wrong skill
        bad_skill = _sample_q(1, skill="Quantum Networking")
        ok, issues = validate_generated_questions(
            [bad_skill],
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=1,
        )
        self.assertFalse(ok)
        self.assertTrue(any("not in selected skills" in m.lower() for m in issues))

    def test_03_retry_recovers_from_invalid_json_then_succeeds(self):
        good_payload = {
            "questions": [
                _sample_q(1, skill="Python Basics", difficulty="Beginner", question="What is a list in Python and how do you append items to it?"),
                _sample_q(2, skill="Python Basics", difficulty="Beginner", question="Explain how a Python for-loop iterates over a tuple with an example."),
            ]
        }
        fake = _FakeClient(
            [
                SimpleNamespace(parsed=None, text="NOT VALID JSON {{{"),
                SimpleNamespace(parsed=TechnicalQuestionSetResponse.model_validate(good_payload), text=json.dumps(good_payload)),
            ]
        )
        res = generate_questions_with_gemini(
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=2,
            client=fake,
        )
        self.assertEqual(res.source, "gemini")
        self.assertEqual(res.attempts, 2)
        self.assertEqual(len(res.questions), 2)

    def test_04_hidden_rubric_used_by_technical_evaluation(self):
        q_item = {
            "question_id": "Q1",
            "question": "How does a decorator modify function behavior in Python?",
            "domain": "Python Programming",
            "skill": "Functions and Modules",
            "difficulty": "Intermediate",
            "question_type": "Conceptual",
            "evaluation_rubric": {
                "expected_concepts": ["higher-order function", "wrapper", "closure", "@syntax"],
                "important_answer_points": [
                    "Accepts a function and returns a wrapped callable",
                    "Uses closure to add behavior before or after execution",
                ],
                "reference_answer": "A decorator is a higher-order function using a wrapper closure and @syntax.",
                "common_mistakes": ["Saying decorators only work on classes"],
                "suggested_evaluation_criteria": {"technical_correctness_focus": "Accurate callable wrapping."},
            },
            "source": "gemini",
        }
        strong = evaluate_technical_answer(
            q_item,
            "In Python, a decorator is a higher-order function applied with @syntax. "
            "It defines a wrapper closure that accepts the target function and adds behavior before calling it.",
        )
        blank = evaluate_technical_answer(q_item, "")
        self.assertTrue(strong["evaluation_rubric_used"])
        self.assertGreater(strong["score"], 75)
        self.assertEqual(strong["question_source"], "gemini")
        self.assertEqual(blank["score"], 0)
        self.assertIn("decorator", blank["suggested_answer"].lower())

    def test_05_error_classification_and_key_redaction(self):
        secret = "AIzaSyFakeSecretKey1234567890ABCDEF"
        sanitized = _sanitize_error_message(f"Error using {secret} with api_key={secret}", api_key=secret)
        self.assertNotIn(secret, sanitized)
        self.assertIn("[REDACTED]", sanitized)

        c1, _, fb1 = classify_gemini_error(_FakeAPIError("API_KEY_INVALID", 401), secret)
        self.assertEqual(c1, "invalid_api_key")
        self.assertTrue(fb1)

        c2, _, fb2 = classify_gemini_error(_FakeAPIError("RESOURCE_EXHAUSTED quota exceeded", 429), secret)
        self.assertEqual(c2, "quota_exceeded")
        self.assertFalse(fb2)

        c3, _, fb3 = classify_gemini_error(_FakeAPIError("Rate limit exceeded", 429), secret)
        self.assertEqual(c3, "rate_limit")
        self.assertFalse(fb3)

        c4, _, fb4 = classify_gemini_error(_FakeAPIError("Model not found", 404), secret)
        self.assertEqual(c4, "model_unavailable")
        self.assertFalse(fb4)

        c5, _, fb5 = classify_gemini_error(ConnectionError("DNS failure"), secret)
        self.assertEqual(c5, "network_error")
        self.assertFalse(fb5)

    def test_06_three_level_fallback_chain_gemini_openai_seeded(self):
        openai_payload = {
            "questions": [
                _sample_q(
                    1,
                    domain="Python Programming",
                    skill="Python Basics",
                    difficulty="Beginner",
                    question="What is the difference between a list and a tuple in Python?",
                ),
                _sample_q(
                    2,
                    domain="Python Programming",
                    skill="Python Basics",
                    difficulty="Beginner",
                    question="How does an if-elif-else statement control execution flow in Python?",
                ),
                _sample_q(
                    3,
                    domain="Python Programming",
                    skill="Python Basics",
                    difficulty="Beginner",
                    question="Write a short example showing how a dictionary stores key-value pairs in Python.",
                ),
            ]
        }
        parsed_openai = TechnicalQuestionSetResponse.model_validate(openai_payload)

        class _FakeOpenAICompletions:
            def __init__(self, result_or_exc, *, use_parse=True):
                self._items = result_or_exc if isinstance(result_or_exc, list) else [result_or_exc]
                self.calls = 0
                self.use_parse = use_parse

            def parse(self, **kwargs):
                self.calls += 1
                nxt = self._items.pop(0)
                if isinstance(nxt, Exception):
                    raise nxt
                return nxt

            def create(self, **kwargs):
                self.calls += 1
                nxt = self._items.pop(0)
                if isinstance(nxt, Exception):
                    raise nxt
                return nxt

        class _FakeOpenAIClient:
            def __init__(self, result_or_exc):
                self._comp = _FakeOpenAICompletions(result_or_exc)
                self.beta = SimpleNamespace(chat=SimpleNamespace(completions=self._comp))
                self.chat = SimpleNamespace(completions=self._comp)

        def _openai_msg(parsed=None, content=""):
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=parsed, content=content))])

        # 1. Gemini succeeds -> OpenAI MUST NOT be called
        ok_gem = _FakeClient([SimpleNamespace(parsed=parsed_openai, text=json.dumps(openai_payload))])
        spy_oa = _FakeOpenAIClient(_openai_msg(parsed=parsed_openai))
        r1 = generate_technical_questions_with_fallback(
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=3,
            client=ok_gem,
            openai_client=spy_oa,
        )
        self.assertEqual(r1.source, "gemini")
        self.assertEqual(r1.source_label, SOURCE_LABELS["gemini"])
        self.assertEqual(spy_oa._comp.calls, 0)

        # 2. Gemini fails (rate limit) -> OpenAI succeeds automatically
        bad_gem = _FakeClient([_FakeAPIError("Rate limit reached", 429)])
        good_oa = _FakeOpenAIClient(_openai_msg(parsed=parsed_openai))
        r2 = generate_technical_questions_with_fallback(
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=3,
            client=bad_gem,
            openai_client=good_oa,
        )
        self.assertEqual(r2.source, "openai")
        self.assertEqual(r2.source_label, SOURCE_LABELS["openai"])
        self.assertEqual(good_oa._comp.calls, 1)
        self.assertEqual(len(r2.questions), 3)
        self.assertEqual(r2.provider_errors["gemini"], "rate_limit")
        for q in r2.questions:
            self.assertEqual(q["source"], "openai")
            self.assertIn("evaluation_rubric", q)

        # 3. Gemini returns invalid JSON across retries -> falls back to OpenAI
        inv_gem = _FakeClient([SimpleNamespace(parsed=None, text="bad json")] * 3)
        good_oa2 = _FakeOpenAIClient(_openai_msg(parsed=parsed_openai))
        r3 = generate_technical_questions_with_fallback(
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=3,
            client=inv_gem,
            openai_client=good_oa2,
        )
        self.assertEqual(r3.source, "openai")
        self.assertEqual(r3.provider_errors["gemini"], "invalid_json")

        # 4. Both Gemini AND OpenAI fail -> strict exact-difficulty seeded fallback
        fail_gem = _FakeClient([_FakeAPIError("API key not valid", 401)])
        fail_oa = _FakeOpenAIClient(_FakeAPIError("Incorrect API key", 401))
        r4 = generate_technical_questions_with_fallback(
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=3,
            client=fail_gem,
            openai_client=fail_oa,
        )
        self.assertTrue(r4.fallback_used)
        self.assertEqual(r4.source, "seeded_fallback")
        self.assertEqual(r4.source_label, SOURCE_LABELS["seeded_fallback"])
        self.assertEqual(len(r4.questions), 3)
        for q in r4.questions:
            self.assertEqual(q["difficulty"], "Beginner")
            self.assertEqual(q["source"], "seeded_fallback")

        # 5. OpenAI returns invalid output across retries -> falls back to seeded bank
        fail_gem2 = _FakeClient([ConnectionError("offline")])
        inv_oa = _FakeOpenAIClient([_openai_msg(parsed=None, content="{broken")] * 3)
        r5 = generate_technical_questions_with_fallback(
            domain="Java Programming",
            skills=["Core Java"],
            difficulty="Beginner",
            num_questions=3,
            client=fail_gem2,
            openai_client=inv_oa,
        )
        self.assertTrue(r5.fallback_used)
        self.assertEqual(r5.source, "seeded_fallback")
        self.assertEqual(r5.provider_errors["openai"], "invalid_json")
        self.assertEqual(len(r5.questions), 3)
        self.assertTrue(all(q["difficulty"] == "Beginner" for q in r5.questions))

        # 6. Strict seeded selector never mixes Advanced into Beginner
        strict_qs = select_strict_seeded_questions(
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=10,
        )
        self.assertTrue(len(strict_qs) >= 5)
        self.assertTrue(all(q["difficulty"] == "Beginner" for q in strict_qs))
        self.assertEqual(len({q["question"] for q in strict_qs}), len(strict_qs))

        # 7. OpenAI secret key redaction
        fake_sk = "sk-proj-TestSecretKey1234567890ABCDEF"
        self.assertNotIn(fake_sk, _sanitize_error_message(f"Auth failed with {fake_sk}", fake_sk))
        oa_code, _, oa_fb = classify_provider_error(_FakeAPIError("Incorrect API key", 401), "OpenAI", fake_sk)
        self.assertEqual(oa_code, "invalid_api_key")
        self.assertTrue(oa_fb)

    def test_07_default_model_when_unset(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GEMINI_MODEL", None)
            os.environ.pop("GEMINI_API_KEY", None)
            os.environ.pop("OPENAI_MODEL", None)
            os.environ.pop("OPENAI_API_KEY", None)
            with mock.patch("src.interviewsense.services.gemini_questions._read_secret_value", return_value=""):
                _, g_model = load_gemini_config()
                _, o_model = load_openai_config()
            self.assertEqual(g_model, DEFAULT_GEMINI_MODEL)
            self.assertEqual(o_model, DEFAULT_OPENAI_MODEL)

def _run_tech_setup_app():
    from src.interviewsense.ui.technical_setup import render_technical_setup_page
    render_technical_setup_page()


class TestGeminiSetupUIIntegration(unittest.TestCase):
    def test_08_setup_ui_persists_generated_questions_and_never_regenerates_on_rerun(self):
        from streamlit.testing.v1 import AppTest

        payload = {
            "questions": [
                _sample_q(1, domain="Python Programming", skill="Python Basics", difficulty="Beginner", question="What is a Python tuple and how does it differ from a list?"),
                _sample_q(2, domain="Python Programming", skill="Python Basics", difficulty="Beginner", question="How do you write a conditional if-else statement in Python?"),
                _sample_q(3, domain="Python Programming", skill="Python Basics", difficulty="Beginner", question="What does the len() built-in function return in Python?"),
            ]
        }
        fake_res_ok = generate_questions_with_gemini(
            domain="Python Programming",
            skills=["Python Basics"],
            difficulty="Beginner",
            num_questions=3,
            client=_FakeClient([SimpleNamespace(parsed=TechnicalQuestionSetResponse.model_validate(payload), text=json.dumps(payload))]),
        )

        with mock.patch(
            "src.interviewsense.ui.technical_setup.generate_technical_questions_with_fallback",
            return_value=fake_res_ok,
        ) as mock_gen:
            at = AppTest.from_function(_run_tech_setup_app, default_timeout=20)
            at.session_state["current_page"] = "technical_setup"
            at.session_state["technical_domain"] = "Python Programming"
            at.session_state["previous_technical_domain"] = "Python Programming"
            at.session_state["technical_skills"] = ["Python Basics"]
            at.session_state["technical_difficulty"] = "Beginner"
            at.session_state["technical_num_questions"] = "3 Questions"
            at.run()
            self.assertEqual(mock_gen.call_count, 0)

            at.button(key="btn_generate_tech_interview").click().run()
            self.assertEqual(mock_gen.call_count, 1)
            self.assertEqual(at.session_state["current_page"], "technical_interview")
            self.assertEqual(len(at.session_state["technical_questions"]), 3)
            self.assertEqual(at.session_state["technical_question_source"], "gemini")
            first_ids = [q["question_id"] for q in at.session_state["technical_questions"]]

            # A fresh rerun with existing questions in session state never regenerates them
            at2 = AppTest.from_function(_run_tech_setup_app, default_timeout=20)
            at2.session_state["current_page"] = "technical_setup"
            at2.session_state["technical_domain"] = "Python Programming"
            at2.session_state["previous_technical_domain"] = "Python Programming"
            at2.session_state["technical_skills"] = ["Python Basics"]
            at2.session_state["technical_difficulty"] = "Beginner"
            at2.session_state["technical_num_questions"] = "3 Questions"
            at2.session_state["technical_questions"] = list(at.session_state["technical_questions"])
            at2.run()
            self.assertEqual(mock_gen.call_count, 1)
            self.assertEqual([q["question_id"] for q in at2.session_state["technical_questions"]], first_ids)

    def test_09_setup_ui_blocks_interview_and_shows_retry_on_non_key_error(self):
        from streamlit.testing.v1 import AppTest
        from src.interviewsense.services.gemini_questions import GeminiGenerationResult

        err_res = GeminiGenerationResult(
            questions=[],
            source="none",
            model="gemini-3.5-flash-lite",
            error_code="rate_limit",
            error_message="Gemini API rate limit reached. Please wait a moment and click Retry.",
            fallback_allowed=False,
        )
        with mock.patch(
            "src.interviewsense.ui.technical_setup.generate_technical_questions_with_fallback",
            return_value=err_res,
        ):
            at = AppTest.from_function(_run_tech_setup_app, default_timeout=20)
            at.session_state["current_page"] = "technical_setup"
            at.session_state["technical_domain"] = "Java Programming"
            at.session_state["previous_technical_domain"] = "Java Programming"
            at.session_state["technical_skills"] = ["Core Java"]
            at.session_state["technical_difficulty"] = "Intermediate"
            at.session_state["technical_num_questions"] = "3 Questions"
            at.run()

            at.button(key="btn_generate_tech_interview").click().run()
            self.assertEqual(at.session_state["current_page"], "technical_setup")
            self.assertIn("rate limit", " ".join(e.value for e in at.error).lower())
            self.assertTrue(any(b.key == "btn_retry_tech_generation" for b in at.button))


if __name__ == "__main__":
    unittest.main()
