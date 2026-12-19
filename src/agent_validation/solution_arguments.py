"""Shell-free parsing and resolution of solution command arguments."""

from __future__ import annotations

import shlex

from .errors import InvalidRequestError


def parse_solution_overrides(
    overrides: str, *, field_name: str = "solution_overrides"
) -> list[str]:
    try:
        arguments = shlex.split(overrides, posix=True)
    except ValueError as exc:
        raise InvalidRequestError(f"Cannot parse {field_name}: {exc}") from exc
    if len(arguments) > 128:
        raise InvalidRequestError(f"{field_name} contains more than 128 arguments")
    return arguments


def resolve_solution_arguments(fixed: str, caller: str) -> list[str]:
    fixed_arguments = parse_solution_overrides(
        fixed, field_name="fixed_solution_overrides"
    )
    caller_arguments = parse_solution_overrides(caller)
    protected = _protected_options(fixed_arguments)
    for argument in caller_arguments:
        option = _option_name(argument)
        if option is None or len(option) <= 2:
            continue
        if any(
            candidate == option or candidate.startswith(option) for candidate in protected
        ):
            raise InvalidRequestError(f"Solution option {option} is fixed by the profile")
    return [*fixed_arguments, *caller_arguments]


def _option_name(argument: str) -> str | None:
    if not argument.startswith("--"):
        return None
    return argument.split("=", 1)[0]


def _protected_options(arguments: list[str]) -> set[str]:
    protected: set[str] = set()
    for index, argument in enumerate(arguments):
        option = _option_name(argument)
        if option is None:
            continue
        protected.add(option)
        if option.startswith("--no-"):
            protected.add("--" + option.removeprefix("--no-"))
            continue
        is_flag = index + 1 == len(arguments) or _option_name(arguments[index + 1])
        if is_flag:
            protected.add("--no-" + option.removeprefix("--"))
    return protected
