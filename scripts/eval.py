#!/usr/bin/env python3
"""Evaluation script to test the agent with sample prompts."""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent.graph import run_agent
from src.config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@dataclass
class EvalPrompt:
    """Evaluation prompt with expected behavior."""

    query: str
    expected_intent: str
    should_use_tool: bool = False
    expected_keywords: Optional[List[str]] = None


EVAL_PROMPTS = [
    EvalPrompt(
        query="I got locked out after entering the wrong password. Can I unlock myself?",
        expected_intent="account_lockout",
        expected_keywords=["30 minutes", "wait", "unlock", "locked"],
    ),
    EvalPrompt(
        query="What are the password rules? Can you list them quickly?",
        expected_intent="password_reset",
        expected_keywords=["8", "uppercase", "lowercase", "special"],
    ),
    EvalPrompt(
        query="Why do I keep getting verification codes when I log in?",
        expected_intent="mfa_issue",
        expected_keywords=["device", "remember", "MFA", "verification"],
    ),
    EvalPrompt(
        query="How often does 'remember this device' expire?",
        expected_intent="device_management",
        expected_keywords=["30 days", "90 days", "expire"],
    ),
    EvalPrompt(
        query="I forgot my username — how do I recover it?",
        expected_intent="username_recovery",
        expected_keywords=["forgot", "username", "recover"],
    ),
    EvalPrompt(
        query="I changed phones and now my codes don't work. What should I do?",
        expected_intent="mfa_issue",
        expected_keywords=["device", "authenticator", "re-enroll", "register"],
    ),
    EvalPrompt(
        query="Please help me reset my password safely.",
        expected_intent="password_reset",
        expected_keywords=["reset", "password", "link", "email"],
    ),
    EvalPrompt(
        query="Can I unlock a phone-banking user without calling support?",
        expected_intent="phone_banking",
        expected_keywords=["phone banking", "unlock", "PIN", "wait"],
    ),
    EvalPrompt(
        query="I signed up, but I'm stuck — where do I finish my setup?",
        expected_intent="enrollment",
        expected_keywords=["enroll", "setup", "email", "verify"],
    ),
    EvalPrompt(
        query="If I start a password reset on a federal holiday, when should I expect the next step?",
        expected_intent="password_reset",
        should_use_tool=True,
        expected_keywords=["business day", "holiday"],
    ),
]


@dataclass
class EvalResult:
    """Result of evaluating a single prompt."""

    query: str
    expected_intent: str
    actual_intent: Optional[str]
    intent_match: bool
    tool_expected: bool
    tool_used: bool
    tool_match: bool
    keywords_found: List[str]
    keywords_missing: List[str]
    keyword_score: float
    latency_ms: int
    answer: str
    error: Optional[str] = None


async def evaluate_prompt(prompt: EvalPrompt) -> EvalResult:
    """Evaluate a single prompt."""
    logger.info(f"Evaluating: {prompt.query[:50]}...")

    start_time = time.time()

    try:
        result = await run_agent(prompt.query)
        latency_ms = int((time.time() - start_time) * 1000)

        actual_intent = result.get("intent")
        intent_match = actual_intent == prompt.expected_intent

        tool_used = len(result.get("tool_calls", [])) > 0
        tool_match = tool_used == prompt.should_use_tool

        keywords_found = []
        keywords_missing = []

        if prompt.expected_keywords:
            answer_lower = result.get("answer", "").lower()
            for keyword in prompt.expected_keywords:
                if keyword.lower() in answer_lower:
                    keywords_found.append(keyword)
                else:
                    keywords_missing.append(keyword)

            keyword_score = len(keywords_found) / len(prompt.expected_keywords)
        else:
            keyword_score = 1.0

        return EvalResult(
            query=prompt.query,
            expected_intent=prompt.expected_intent,
            actual_intent=actual_intent,
            intent_match=intent_match,
            tool_expected=prompt.should_use_tool,
            tool_used=tool_used,
            tool_match=tool_match,
            keywords_found=keywords_found,
            keywords_missing=keywords_missing,
            keyword_score=keyword_score,
            latency_ms=latency_ms,
            answer=result.get("answer", ""),
        )

    except Exception as e:
        latency_ms = int((time.time() - start_time) * 1000)
        logger.error(f"Error evaluating prompt: {e}")

        return EvalResult(
            query=prompt.query,
            expected_intent=prompt.expected_intent,
            actual_intent=None,
            intent_match=False,
            tool_expected=prompt.should_use_tool,
            tool_used=False,
            tool_match=False,
            keywords_found=[],
            keywords_missing=prompt.expected_keywords or [],
            keyword_score=0.0,
            latency_ms=latency_ms,
            answer="",
            error=str(e),
        )


def print_results(results: list[EvalResult]) -> None:
    """Print evaluation results."""
    print("\n" + "=" * 80)
    print("EVALUATION RESULTS")
    print("=" * 80 + "\n")

    total = len(results)
    intent_correct = sum(1 for r in results if r.intent_match)
    tool_correct = sum(1 for r in results if r.tool_match)
    errors = sum(1 for r in results if r.error)

    latencies = [r.latency_ms for r in results if not r.error]
    avg_latency = sum(latencies) / len(latencies) if latencies else 0
    p95_latency = sorted(latencies)[int(len(latencies) * 0.95)] if latencies else 0
    max_latency = max(latencies) if latencies else 0

    keyword_scores = [r.keyword_score for r in results if not r.error]
    avg_keyword_score = sum(keyword_scores) / len(keyword_scores) if keyword_scores else 0

    print("SUMMARY")
    print("-" * 40)
    print(f"Total prompts:     {total}")
    print(f"Intent accuracy:   {intent_correct}/{total} ({intent_correct/total*100:.1f}%)")
    print(f"Tool accuracy:     {tool_correct}/{total} ({tool_correct/total*100:.1f}%)")
    print(f"Keyword coverage:  {avg_keyword_score*100:.1f}%")
    print(f"Errors:            {errors}")
    print()
    print("LATENCY")
    print("-" * 40)
    print(f"Average:           {avg_latency:.0f}ms")
    print(f"P95:               {p95_latency:.0f}ms")
    print(f"Max:               {max_latency:.0f}ms")
    print()

    print("DETAILED RESULTS")
    print("-" * 40)

    for i, result in enumerate(results, 1):
        status = "PASS" if result.intent_match and result.tool_match else "FAIL"
        print(f"\n[{i}] {status} - {result.query[:60]}...")
        print(f"    Intent: {result.actual_intent} (expected: {result.expected_intent}) {'✓' if result.intent_match else '✗'}")
        print(f"    Tool used: {result.tool_used} (expected: {result.tool_expected}) {'✓' if result.tool_match else '✗'}")
        print(f"    Keywords: {result.keyword_score*100:.0f}% ({len(result.keywords_found)}/{len(result.keywords_found)+len(result.keywords_missing)})")
        print(f"    Latency: {result.latency_ms}ms")

        if result.keywords_missing:
            print(f"    Missing: {', '.join(result.keywords_missing)}")

        if result.error:
            print(f"    ERROR: {result.error}")

    print("\n" + "=" * 80)

    if p95_latency > 5000:
        print("WARNING: P95 latency exceeds 5s target")
    else:
        print(f"LATENCY TARGET: P95 {p95_latency}ms < 5000ms ✓")


async def main() -> int:
    """Run the evaluation."""
    settings = get_settings()

    if not settings.openai_api_key:
        logger.error("OPENAI_API_KEY not set. Cannot run evaluation.")
        return 1

    logger.info(f"Running evaluation with {len(EVAL_PROMPTS)} prompts")
    logger.info(f"LLM Model: {settings.llm_model}")

    results = []
    for prompt in EVAL_PROMPTS:
        result = await evaluate_prompt(prompt)
        results.append(result)

    print_results(results)

    total = len(results)
    passed = sum(1 for r in results if r.intent_match and r.tool_match and not r.error)

    if passed == total:
        logger.info("All evaluations passed!")
        return 0
    else:
        logger.warning(f"Evaluation completed with {total - passed} failures")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
