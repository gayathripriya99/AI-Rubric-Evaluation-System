import json
import math
from typing import TypedDict, Any

from langgraph.graph import StateGraph, START, END
from langchain_ollama import ChatOllama

from rag.evaluator import evaluate_answer
from rag.ollama_config import OLLAMA_BASE_URL, OLLAMA_MODEL


class EvaluationState(TypedDict, total=False):
    question: str
    student_answer: str
    rubric: str
    max_score: float
    evaluation: dict[str, Any]
    verification: dict[str, Any]
    status: str


verifier_llm = ChatOllama(
   model=OLLAMA_MODEL,
    base_url=OLLAMA_BASE_URL,
    temperature=0,
    format="json",
    num_predict=192,
    repeat_last_n=64,
    repeat_penalty=1.1
)


def validate_criterion_scoring(evaluation, max_score):
    """Independently validate rubric structure and criterion arithmetic."""

    issues = []

    if not isinstance(evaluation, dict):
        return ["Evaluation report is not a valid object."]

    if (
        isinstance(max_score, bool)
        or not isinstance(max_score, (int, float))
        or not math.isfinite(max_score)
        or max_score <= 0
    ):
        return ["Maximum score is invalid."]

    rubric_validation = evaluation.get("rubric_validation")

    if not isinstance(rubric_validation, dict):
        issues.append("Rubric validation metadata is missing or invalid.")
    else:
        rubric_status = rubric_validation.get("status")
        rubric_mode = rubric_validation.get("mode")

        if rubric_status == "valid":
            if rubric_mode != "explicit":
                issues.append("Explicit rubric mode is missing or inconsistent.")

            declared_criteria = rubric_validation.get("criteria")
            breakdown = evaluation.get("criterion_scores")

            if (
                not isinstance(declared_criteria, list)
                or not declared_criteria
            ):
                issues.append("Explicit rubric criteria are missing.")
            elif not isinstance(breakdown, list):
                issues.append("Evaluated criteria are missing.")
            else:
                declared_names = []
                evaluated_names = []

                for item in declared_criteria:
                    if not isinstance(item, dict):
                        issues.append("Declared rubric criterion is invalid.")
                        continue

                    name = item.get("criterion")
                    maximum = item.get("max_marks")

                    if not isinstance(name, str) or not name.strip():
                        issues.append("Declared rubric criterion name is invalid.")
                        continue

                    if (
                        isinstance(maximum, bool)
                        or not isinstance(maximum, (int, float))
                        or not math.isfinite(maximum)
                        or maximum <= 0
                    ):
                        issues.append("Declared rubric maximum marks are invalid.")
                        continue

                    declared_names.append((name.strip().casefold(), float(maximum)))

                for item in breakdown:
                    if not isinstance(item, dict):
                        continue

                    name = item.get("criterion")
                    maximum = item.get("max_marks")

                    if not isinstance(name, str) or not name.strip():
                        continue

                    evaluated_names.append((name.strip().casefold(), maximum))

                if len(declared_names) != len(declared_criteria):
                    issues.append("Declared rubric criteria contain invalid entries.")

                if len(evaluated_names) != len(breakdown):
                    issues.append("Evaluated criteria contain invalid entries.")

                if len(declared_names) != len(evaluated_names):
                    issues.append("Evaluated criteria do not match the rubric structure.")
                elif declared_names:
                    for expected, actual in zip(declared_names, evaluated_names):
                        if expected[0] != actual[0]:
                            issues.append("Evaluated criterion names do not match the rubric.")
                            break

                        actual_maximum = actual[1]

                        if (
                            isinstance(actual_maximum, bool)
                            or not isinstance(actual_maximum, (int, float))
                            or not math.isfinite(actual_maximum)
                            or not math.isclose(
                                float(actual_maximum),
                                expected[1],
                                rel_tol=0,
                                abs_tol=0.01
                            )
                        ):
                            issues.append(
                                "Evaluated criterion maximum marks do not match the rubric."
                            )
                            break

        elif rubric_status == "unstructured":
            if rubric_mode != "holistic":
                issues.append("Unstructured rubric mode is missing or inconsistent.")

            breakdown = evaluation.get("criterion_scores")

            if not isinstance(breakdown, list) or len(breakdown) != 1:
                issues.append("Holistic rubric must have exactly one criterion.")
            else:
                item = breakdown[0]

                if not isinstance(item, dict):
                    issues.append("Holistic rubric criterion is invalid.")
                else:
                    if item.get("criterion") != "Overall rubric compliance":
                        issues.append("Holistic rubric criterion name is invalid.")

                    maximum = item.get("max_marks")

                    if (
                        isinstance(maximum, bool)
                        or not isinstance(maximum, (int, float))
                        or not math.isfinite(maximum)
                        or not math.isclose(
                            float(maximum),
                            float(max_score),
                            rel_tol=0,
                            abs_tol=0.01
                        )
                    ):
                        issues.append(
                            "Holistic criterion maximum must equal the question maximum."
                        )
        else:
            issues.append("Rubric status is invalid or unrecognized.")

    score = evaluation.get("score")

    if (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not math.isfinite(score)
    ):
        issues.append("Overall score is missing or invalid.")

    breakdown = evaluation.get("criterion_scores")

    if not isinstance(breakdown, list) or not breakdown:
        issues.append("Criterion-level scoring breakdown is missing.")
        return issues

    awarded_total = 0.0
    maximum_total = 0.0

    for index, criterion in enumerate(breakdown, start=1):

        if not isinstance(criterion, dict):
            issues.append(f"Criterion {index} is not a valid object.")
            continue

        name = criterion.get("criterion")
        awarded = criterion.get("awarded_marks")
        maximum = criterion.get("max_marks")

        if not isinstance(name, str) or not name.strip():
            issues.append(f"Criterion {index} has an invalid name.")

        if (
            isinstance(awarded, bool)
            or not isinstance(awarded, (int, float))
            or not math.isfinite(awarded)
            or awarded < 0
        ):
            issues.append(f"Criterion {index} has invalid awarded marks.")
            continue

        if (
            isinstance(maximum, bool)
            or not isinstance(maximum, (int, float))
            or not math.isfinite(maximum)
            or maximum <= 0
        ):
            issues.append(f"Criterion {index} has invalid maximum marks.")
            continue

        if awarded > maximum:
            issues.append(
                f"Criterion {index} awards more than its maximum marks."
            )

        awarded_total += awarded
        maximum_total += maximum

    if not math.isclose(
        maximum_total, max_score, rel_tol=0, abs_tol=0.01
    ):
        issues.append(
            "Criterion maximum marks do not equal the question maximum."
        )

    if (
        isinstance(score, (int, float))
        and not isinstance(score, bool)
        and math.isfinite(score)
        and not math.isclose(
            awarded_total, score, rel_tol=0, abs_tol=0.01
        )
    ):
        issues.append(
            "Overall score does not equal the sum of criterion marks."
        )

    if (
        isinstance(score, (int, float))
        and not isinstance(score, bool)
        and math.isfinite(score)
        and not 0 <= score <= max_score
    ):
        issues.append("Overall score is outside the permitted range.")

    scoring_validation = evaluation.get("scoring_validation")

    if (
        not isinstance(scoring_validation, dict)
        or scoring_validation.get("valid") is not True
    ):
        issues.append(
            "Evaluator scoring validation is missing or unsuccessful."
        )

    return issues

def evaluator_agent(state: EvaluationState):
    print("\n[Evaluator Agent] Evaluating answer...")

    report = evaluate_answer(
        question=state["question"],
        student_answer=state["student_answer"],
        rubric=state["rubric"],
        max_score=state["max_score"]
    )

    return {"evaluation": report}


def verifier_agent(state: EvaluationState):
    print("\n[Verifier Agent] Verifying evaluation...")

    evaluation = state["evaluation"]


    if not isinstance(evaluation, dict):
        return {
            "verification": {
                "valid": False,
                "issues": [
                    "AI evaluator returned an invalid evaluation report."
                ],
                "recommendation": (
                    "Manual review required. No AI score was assigned."
                )
            }
        }
    if evaluation.get("evaluation_status") == "manual_review_required":
        return {
            "verification": {
                "valid": False,
                "issues": [
                    "AI evaluator did not produce a valid structured evaluation."
                ],
                "recommendation": (
                    "Manual review required. No AI score was assigned."
                )
            }
        }

    prompt = f"""
You are an independent educational evaluation verifier.

Review the evaluation using the question, student answer, and rubric.

QUESTION: {state["question"]}
STUDENT ANSWER: {state["student_answer"]}
RUBRIC: {state["rubric"]}
MAXIMUM SCORE: {state["max_score"]}
EVALUATION: {json.dumps(evaluation, ensure_ascii=False)}

Check:
1. Score is within the permitted range.
2. Feedback matches the actual answer.
3. Strengths are supported by the answer.
4. Missing concepts are genuinely missing.
5. The evaluation follows the rubric.
6. Every rubric criterion has an appropriate score.
7. Awarded marks do not exceed criterion maximum marks.
8. Criterion maximum marks add up to the question maximum.
9. Overall score equals the sum of criterion awarded marks.
10. Missing or inconsistent criterion scoring is invalid.

Return JSON only:
{{
  "valid": true,
  "issues": [],
  "recommendation": "Brief explanation"
}}

If uncertain or if any scoring inconsistency exists, return valid=false.
"""

    try:
        response = verifier_llm.invoke(prompt)
    except Exception as exc:
        print(
            f"\n[Verifier Agent] Verification failed: "
            f"{type(exc).__name__}"
        )
        return {
            "verification": {
                "valid": False,
                "issues": [
                    "Verifier model could not complete verification."
                ],
                "recommendation": (
                    "Manual review required. The AI score is not verified."
                )
            }
        }

    try:
        verification = json.loads(response.content)
    except (json.JSONDecodeError, TypeError):
        verification = None

    if not isinstance(verification, dict):
        verification = {
            "valid": False,
            "issues": ["Verifier returned an invalid JSON object."],
            "recommendation": "Manual review required."
        }

    issues = verification.get("issues", [])

    if not isinstance(issues, list):
        issues = ["Verifier returned an invalid issues field."]
        verification["valid"] = False
    elif any(not isinstance(issue, str) for issue in issues):
        issues = ["Verifier returned invalid issue entries."]
        verification["valid"] = False

    if not isinstance(verification.get("valid"), bool):
        verification["valid"] = False

    if not isinstance(verification.get("recommendation"), str):
        verification["recommendation"] = "Manual review required."
        verification["valid"] = False

    # Independently verify criterion-level scoring.
    scoring_issues = validate_criterion_scoring(
        evaluation,
        state["max_score"]
    )

    issues.extend(scoring_issues)

    # Any unresolved issue must require manual review.
    if issues:
        verification["valid"] = False

    verification["issues"] = issues

    return {"verification": verification}


def route_after_verification(state: EvaluationState):
    verification = state["verification"]

    if verification.get("valid") is True:
        return "accept"

    return "review"


def accept_result(state: EvaluationState):
    print("\n[Workflow] Evaluation accepted after verification.")
    return {"status": "verified"}


def flag_for_review(state: EvaluationState):
    print("\n[Workflow] Evaluation flagged for manual review.")
    return {"status": "manual_review_required"}


workflow = StateGraph(EvaluationState)

workflow.add_node("evaluator", evaluator_agent)
workflow.add_node("verifier", verifier_agent)
workflow.add_node("accept", accept_result)
workflow.add_node("review", flag_for_review)

workflow.add_edge(START, "evaluator")
workflow.add_edge("evaluator", "verifier")

workflow.add_conditional_edges(
    "verifier",
    route_after_verification,
    {
        "accept": "accept",
        "review": "review"
    }
)

workflow.add_edge("accept", END)
workflow.add_edge("review", END)

evaluation_graph = workflow.compile()


if __name__ == "__main__":
    sample_input = {
        "question": "What is FIFO in restaurant inventory management?",
        "student_answer": (
            "FIFO means First In, First Out. "
            "Older food stock should be used before newer stock."
        ),
        "rubric": (
            "- Correctly expand FIFO: 3 marks.\n"
            "- Explain older stock first: 4 marks.\n"
            "- Explain how it reduces food waste: 3 marks."
        ),
        "max_score": 10
    }

    result = evaluation_graph.invoke(sample_input)

    print("\n========== FINAL RESULT ==========")
    print(json.dumps(result, indent=4, ensure_ascii=False))
