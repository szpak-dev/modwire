"""Check the full CI collection against the reviewed fixture-backed cases.

An integer in tests/language_cases.json applies to every registered language.
Per-language counts cover distinct native variants and their boundary controls.
Cross-language catalog loops and language-independent tests run separately.
"""

import json
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from modwire.application import ModwireApplication


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(items: list[pytest.Function]) -> None:
    languages = ModwireApplication.create().supported_languages()
    inventory = json.loads((Path(__file__).resolve().parents[1] / "tests/language_cases.json").read_text())
    actual: dict[str, Counter[str]] = defaultdict(Counter)
    variants: dict[tuple[str, tuple[tuple[str, str], ...]], Counter[str]] = defaultdict(Counter)
    for item in items:
        names = {"language", "native_language"}.intersection(item.fixturenames)
        if not names:
            continue
        (name,) = names
        case = item.originalname
        language = item.callspec.params[name]
        actual[case][language] += 1
        if name == "native_language":
            variant = tuple(sorted((key, repr(value)) for key, value in item.callspec.params.items() if key != name))
            variants[case, variant][language] += 1
    errors = []
    for case in sorted(set(inventory) | set(actual)):
        if case not in inventory:
            errors.append(f"{case} needs a fixture expectation")
            continue
        count = inventory[case]
        expected = dict.fromkeys(languages, count) if type(count) is int else count
        if set(expected) != set(languages) or min(expected.values()) < 1 or actual[case] != expected:
            errors.append(f"{case} requires {expected}, collected {dict(actual[case])}")
    for (case, variant), outcomes in variants.items():
        if outcomes != dict.fromkeys(languages, 1):
            errors.append(f"{case} {variant} has incomplete native fixture coverage {dict(outcomes)}")
    if errors:
        raise pytest.UsageError("\n".join(errors))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item: pytest.Function):
    report = yield
    if report.skipped and {"language", "native_language"}.intersection(item.fixturenames):
        report.outcome = "failed"
        report.longrepr = f"{item.nodeid} skipped its required language outcome"
    return report
