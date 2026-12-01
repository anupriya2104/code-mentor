"""The eval config must load and run end to end (offline, with PromptBench's mock model)."""
from pathlib import Path

import pytest

promptbench = pytest.importorskip("promptbench")
from promptbench.config import load_config  # noqa: E402
from promptbench.runner import ExperimentRunner  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_eval_uses_the_same_prompts_and_wrapping_as_the_app():
    from backend.app import load_prompt
    from backend.guardrails import wrap_question

    cfg = load_config(ROOT / "eval" / "code_mentor.yaml")
    for p in cfg.prompts:
        assert p.system == load_prompt(p.name)
        assert p.template.format(input="hi") == wrap_question("hi")


def test_eval_runs_offline_with_mock_model():
    cfg = load_config(ROOT / "eval" / "code_mentor.yaml")
    for m in cfg.models:
        m.provider, m.model = "mock", "mock-pro"
    records = ExperimentRunner(cfg).run()
    assert len(records) == 32 * 3 * cfg.repeats
    assert all(r.error is None and r.composite is not None for r in records)
