"""Exa-backed, preview-first code search.

The preview deliberately uses Exa highlights directly. No model is involved in
the rendering loop; token accounting uses the same tiktoken encoding for both
the returned highlight preview and returned full text.
"""

from __future__ import annotations

from typing import Any


class CodeSearchError(RuntimeError):
    """A user-safe error from the Exa search boundary."""


def _tokenizer():
    try:
        import tiktoken
    except ImportError as exc:  # pragma: no cover - deployment configuration
        raise CodeSearchError("Code Search Tool requires the tiktoken package") from exc
    return tiktoken.get_encoding("cl100k_base")


def _first_two_lines(highlights: Any) -> list[str]:
    lines: list[str] = []
    for item in highlights or []:
        lines.extend(str(item).splitlines() or [str(item)])
        if len(lines) >= 2:
            break
    return lines[:2]


def _result_value(result: Any, name: str, default: Any = None) -> Any:
    if isinstance(result, dict):
        return result.get(name, default)
    return getattr(result, name, default)


def search_code(query: str, api_key: str, num_results: int = 5) -> dict[str, Any]:
    """Run exactly one Exa lite search and prepare direct preview output."""
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 400:
        raise CodeSearchError("Query must be between 1 and 400 characters")
    if not api_key:
        raise CodeSearchError("EXA_API_KEY is not configured")
    try:
        from exa_py import Exa
    except ImportError as exc:  # pragma: no cover - deployment configuration
        raise CodeSearchError("Code Search Tool requires the exa-py package") from exc

    exa = Exa(api_key=api_key)
    # highlights are rendered directly; text is requested only so the same
    # tokenizer can calculate an actual per-result reduction.
    response = exa.search(
        query.strip(),
        type="lite",
        num_results=num_results,
        contents={"highlights": True, "text": True},
    )
    encoding = _tokenizer()
    output: list[dict[str, Any]] = []
    for result in response.results:
        highlights = _first_two_lines(_result_value(result, "highlights", []))
        full_text = _result_value(result, "text", "") or ""
        highlight_text = "\n".join(highlights)
        full_tokens = len(encoding.encode(full_text))
        highlight_tokens = len(encoding.encode(highlight_text))
        reduction_tokens = max(full_tokens - highlight_tokens, 0)
        reduction_percent = round((reduction_tokens / full_tokens) * 100, 1) if full_tokens else None
        output.append({
            "title": _result_value(result, "title", "Untitled"),
            "url": _result_value(result, "url", ""),
            "highlights": highlights,
            "token_count": {
                "highlights": highlight_tokens,
                "full_text": full_tokens,
                "reduction": reduction_tokens,
                "reduction_percent": reduction_percent,
            },
        })
    return {
        "query": query.strip(),
        "type": "lite",
        "num_results": num_results,
        "results": output,
    }
