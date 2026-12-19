from __future__ import annotations

import pytest

from agent_validation import solution_arguments
from agent_validation.errors import InvalidRequestError


def test_effective_arguments_place_fixed_before_caller() -> None:
    effective = solution_arguments.resolve_solution_arguments(
        "--model openai:qwen3.6-27b --thinking",
        "--log-level ERROR --seed {repeat}",
    )
    assert effective == [
        "--model",
        "openai:qwen3.6-27b",
        "--thinking",
        "--log-level",
        "ERROR",
        "--seed",
        "{repeat}",
    ]


@pytest.mark.parametrize(
    "caller",
    [
        "--model openai:caller",
        "--model=openai:caller",
        "--thinking",
        "--no-thinking",
        "--mod openai:caller",
        "--temp 0.7",
    ],
)
def test_fixed_option_conflicts_are_rejected(caller: str) -> None:
    with pytest.raises(InvalidRequestError, match="fixed by the profile"):
        solution_arguments.resolve_solution_arguments(
            "--model openai:fixed --thinking --temperature 0.6", caller
        )


def test_fixed_arguments_work_without_caller_arguments() -> None:
    assert solution_arguments.resolve_solution_arguments(
        "--model openai:fixed --thinking", ""
    ) == ["--model", "openai:fixed", "--thinking"]


def test_non_fixed_caller_options_remain_allowed() -> None:
    effective = solution_arguments.resolve_solution_arguments(
        "--model openai:fixed", "--log-level ERROR --output-mode code"
    )
    assert effective == [
        "--model",
        "openai:fixed",
        "--log-level",
        "ERROR",
        "--output-mode",
        "code",
    ]
