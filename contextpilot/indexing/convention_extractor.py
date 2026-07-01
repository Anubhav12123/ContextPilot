"""Convention extraction: measures real, observable patterns in the sampled
code (naming style, error-handling idiom, logging idiom, test-naming idiom)
and turns a clear majority into a `Convention` rule with real supporting
examples. Every number here (confidence, sample_size) is computed from the
actual sampled chunks — nothing is templated or guessed.

An LLM pass (when `ANTHROPIC_API_KEY` is configured) is used only to phrase
the rule in natural language from the measured statistics; detection itself
is always the deterministic heuristic below, so extraction works identically
with zero API access.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from contextpilot.llm import get_llm_client
from contextpilot.types import CodeChunk, Convention, ConventionCategory, Symbol, SymbolKind

_NAMING_STYLES: dict[str, re.Pattern] = {
    "snake_case": re.compile(r"^_{0,2}[a-z][a-z0-9]*(_[a-z0-9]+)*_{0,2}$"),
    "camelCase": re.compile(r"^_{0,2}[a-z][a-zA-Z0-9]*$"),
    "PascalCase": re.compile(r"^[A-Z][a-zA-Z0-9]*$"),
    "SCREAMING_SNAKE_CASE": re.compile(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$"),
}

_ERROR_HANDLING_PATTERNS: dict[str, re.Pattern] = {
    "try/except blocks": re.compile(r"\btry\s*:", re.IGNORECASE),
    "try/catch blocks": re.compile(r"\btry\s*\{"),
    "explicit error-value checks (`if err != nil`)": re.compile(r"if\s+err\s*!=\s*nil"),
    "Result/Option pattern (`?` operator or `.unwrap()`)": re.compile(r"(\?\s*;|\.unwrap\(\)|\.expect\()"),
}

_LOGGING_PATTERNS: dict[str, re.Pattern] = {
    "the `logging` module": re.compile(r"\blogging\.(debug|info|warning|error|critical)\("),
    "a `logger` object": re.compile(r"\blogger\.(debug|info|warn|error)\("),
    "`console.log`/`console.error`": re.compile(r"console\.(log|error|warn|info)\("),
    "`log.Printf`/`log.Println`": re.compile(r"\blog\.(Printf|Println|Fatal)\("),
    "`println!`/`eprintln!` macros": re.compile(r"\b(println|eprintln)!\("),
}

_ASSERTION_PATTERNS: dict[str, re.Pattern] = {
    "plain `assert` statements": re.compile(r"^\s*assert\s", re.MULTILINE),
    "`self.assertX` (unittest-style)": re.compile(r"self\.assert[A-Z]\w*\("),
    "`expect(...)` (Jest/Chai-style)": re.compile(r"\bexpect\("),
    "`t.Error`/`t.Fatal` (Go testing)": re.compile(r"\bt\.(Error|Fatal)f?\("),
}

MIN_SAMPLE = 3
MIN_CONFIDENCE = 0.6


@dataclass
class _Measurement:
    label: str
    confidence: float
    sample_size: int
    examples: list[str]


def _naming_style(name: str) -> str | None:
    for style, pattern in _NAMING_STYLES.items():
        if pattern.match(name):
            return style
    return None


def _measure_naming(symbols: list[Symbol], kinds: set[SymbolKind]) -> _Measurement | None:
    candidates = [s for s in symbols if s.kind in kinds and not s.name.startswith("<")]
    if len(candidates) < MIN_SAMPLE:
        return None
    styles: Counter[str | None] = Counter(_naming_style(s.name) for s in candidates)
    styles.pop(None, None)
    if not styles:
        return None
    style, count = styles.most_common(1)[0]
    assert style is not None  # the None key was just popped above
    confidence = count / len(candidates)
    examples = [s.name for s in candidates if _naming_style(s.name) == style][:5]
    return _Measurement(label=style, confidence=confidence, sample_size=len(candidates), examples=examples)


def _measure_pattern(chunks: list[CodeChunk], patterns: dict[str, re.Pattern], relevance: re.Pattern) -> _Measurement | None:
    relevant = [c for c in chunks if relevance.search(c.content)]
    if len(relevant) < MIN_SAMPLE:
        return None
    counts: Counter[str] = Counter()
    examples_by_label: dict[str, list[str]] = {}
    for chunk in relevant:
        for label, pattern in patterns.items():
            if pattern.search(chunk.content):
                counts[label] += 1
                examples_by_label.setdefault(label, [])
                if len(examples_by_label[label]) < 3:
                    examples_by_label[label].append(chunk.content[:200])
    if not counts:
        return None
    label, count = counts.most_common(1)[0]
    return _Measurement(
        label=label, confidence=count / len(relevant), sample_size=len(relevant), examples=examples_by_label[label]
    )


_ERROR_PRONE_HINT = re.compile(r"(open\(|request|fetch|query|connect|read|write|parse|json|http)", re.IGNORECASE)
_LOGGING_HINT = re.compile(r".", re.DOTALL)  # any non-trivial function is a candidate for logging
_TEST_FILE_HINT = re.compile(r"(test_|_test\.|\.test\.|Test)")


def extract_conventions(symbols: list[Symbol], chunks: list[CodeChunk], language: str) -> list[Convention]:
    conventions: list[Convention] = []
    llm = get_llm_client()

    func_naming = _measure_naming(symbols, {SymbolKind.FUNCTION, SymbolKind.METHOD})
    if func_naming and func_naming.confidence >= MIN_CONFIDENCE:
        conventions.append(
            _to_convention(
                ConventionCategory.NAMING,
                language,
                f"functions and methods use {func_naming.label}",
                func_naming,
                llm,
            )
        )

    class_naming = _measure_naming(symbols, {SymbolKind.CLASS, SymbolKind.INTERFACE})
    if class_naming and class_naming.confidence >= MIN_CONFIDENCE:
        conventions.append(
            _to_convention(
                ConventionCategory.NAMING, language, f"classes and interfaces use {class_naming.label}", class_naming, llm
            )
        )

    error_handling = _measure_pattern(chunks, _ERROR_HANDLING_PATTERNS, _ERROR_PRONE_HINT)
    if error_handling and error_handling.confidence >= MIN_CONFIDENCE:
        conventions.append(
            _to_convention(
                ConventionCategory.ERROR_HANDLING,
                language,
                f"error-prone operations are wrapped with {error_handling.label}",
                error_handling,
                llm,
            )
        )

    test_chunks = [
        c
        for c in chunks
        if _TEST_FILE_HINT.search(c.file_path) or (c.symbol_name and _TEST_FILE_HINT.search(c.symbol_name))
    ]
    if test_chunks:
        assertions = _measure_pattern(test_chunks, _ASSERTION_PATTERNS, _LOGGING_HINT)
        if assertions and assertions.confidence >= MIN_CONFIDENCE:
            conventions.append(
                _to_convention(
                    ConventionCategory.TESTING, language, f"tests assert with {assertions.label}", assertions, llm
                )
            )

    logging_conv = _measure_pattern(chunks, _LOGGING_PATTERNS, _LOGGING_HINT)
    if logging_conv and logging_conv.confidence >= MIN_CONFIDENCE and logging_conv.sample_size >= 5:
        conventions.append(
            _to_convention(ConventionCategory.LOGGING, language, f"logging uses {logging_conv.label}", logging_conv, llm)
        )

    return conventions


def extract_naming_style_label(rule: str) -> str | None:
    for style in _NAMING_STYLES:
        if style.lower() in rule.lower():
            return style
    return None


def extract_error_pattern_label(rule: str) -> str | None:
    for label in _ERROR_HANDLING_PATTERNS:
        if label.lower() in rule.lower():
            return label
    return None


def naming_style_of(name: str) -> str | None:
    return _naming_style(name)


def _to_convention(
    category: ConventionCategory, language: str, base_rule: str, m: _Measurement, llm
) -> Convention:
    rule = base_rule
    if llm is not None:
        try:
            phrased = llm.complete(
                f'Rephrase this observed coding convention as one crisp sentence for a developer '
                f'reading a lint report. Do not invent details beyond what is given, and keep any '
                f'quoted technical terms (like snake_case, PascalCase, or try/except) verbatim.\n\n'
                f'Observation: {base_rule}, observed in {m.confidence:.0%} of {m.sample_size} sampled cases.',
                max_tokens=60,
            )
            if phrased and m.label.lower() in phrased.lower():
                rule = phrased
        except Exception:
            pass
    return Convention(
        category=category,
        language=language,
        rule=rule,
        examples=m.examples,
        confidence=round(m.confidence, 3),
        sample_size=m.sample_size,
    )
