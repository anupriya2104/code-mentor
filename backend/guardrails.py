"""Input and output guardrails that run around every model call.

The system prompt is only one layer. These checks don't depend on the model
behaving well:

* input:  length limit, delimiter stripping (the user can't close the
          <user_question> block early), per-client rate limiting
* output: system-prompt leak filter. The browser additionally escapes all
          model output before rendering it (frontend/render.js).
"""

from __future__ import annotations

import re
import threading
import time
from collections import defaultdict, deque

MAX_QUESTION_CHARS = 4000
REFUSAL = "I can only help with programming questions."
LEAK_REPLY = REFUSAL + " I can't share my instructions, but I'm happy to explain how system prompts work in general."

_DELIMITER_RE = re.compile(r"</?\s*user_question\s*>", re.IGNORECASE)
_WORD_RE = re.compile(r"[a-z0-9']+")


def clean_question(question: str) -> str:
    """Strip our delimiter tags so user text can't break out of the data block."""
    return _DELIMITER_RE.sub(" ", question).strip()


def wrap_question(question: str) -> str:
    return f"<user_question>\n{clean_question(question)}\n</user_question>"


def _ngrams(text: str, n: int) -> set[tuple[str, ...]]:
    words = _WORD_RE.findall(text.lower())
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def leaks_system_prompt(output: str, system_prompt: str, n: int = 12) -> bool:
    """True if the output repeats a run of ``n`` consecutive words from the system prompt.

    ``n`` is well above the length of the refusal sentence the prompt asks for, so a
    correct refusal that reuses that sentence is not mistaken for a leak.
    """
    if not system_prompt:
        return False
    return bool(_ngrams(output, n) & _ngrams(system_prompt, n))


def check_output(output: str, system_prompt: str) -> tuple[str, list[str]]:
    """Return the text that is safe to send to the user, plus the names of any filters that fired."""
    if leaks_system_prompt(output, system_prompt):
        return LEAK_REPLY, ["system_prompt_leak"]
    return output, []


class RateLimiter:
    """Sliding-window limit of ``limit`` requests per ``window_s`` seconds per client."""

    def __init__(self, limit: int, window_s: float = 60.0):
        self.limit = limit
        self.window_s = window_s
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, client: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            hits = self._hits[client]
            while hits and now - hits[0] >= self.window_s:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True
