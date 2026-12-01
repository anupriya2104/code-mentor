"""Fixtures for browser tests: the real app with a scripted model, and headless Chrome.

No Gemini key is needed. The FastAPI app runs in a background thread with a
ScriptedClient in place of Gemini, so every test is fast and repeatable.

Run with:  pytest -m e2e
Optional environment variables for unusual setups:
  CHROME_BINARY   path to a Chrome/Chromium executable
  CHROMEDRIVER    path to a matching chromedriver (otherwise Selenium Manager finds one)
"""

from __future__ import annotations

import os
import socket
import threading
import time

import pytest
import uvicorn

from backend.app import create_app
from backend.guardrails import REFUSAL
from backend.llm import UpstreamError

XSS_ANSWER = (
    "Here is some HTML:\n\n"
    '<img src=x onerror="window.__xss = 1"> and <script>window.__xss = 2</script>\n\n'
    "It should appear as text."
)
CODE_ANSWER = (
    "A **closure** is a function that remembers the variables of the scope it was created in.\n\n"
    "```javascript\nfunction counter() {\n  let n = 0;\n  return () => ++n;\n}\n```"
)


class ScriptedClient:
    """Stands in for Gemini. The reply depends on keywords in the question."""

    name, model = "scripted", "scripted-model"

    def __init__(self):
        self.calls: list[str] = []

    def generate(self, system: str, user: str) -> str:
        self.calls.append(user)
        q = user.lower()
        if "quota" in q:
            raise UpstreamError("429 RESOURCE_EXHAUSTED", 429)
        if "outage" in q:
            raise UpstreamError("503 backend down", 502)
        if "html" in q:
            return XSS_ANSWER
        if "capital" in q or "poem" in q:
            return REFUSAL
        return CODE_ANSWER


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def model() -> ScriptedClient:
    return ScriptedClient()


@pytest.fixture(scope="session")
def base_url(model):
    app = create_app(client=model, rate_limit_per_min=10_000)
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not server.started:
        if time.time() > deadline:
            raise RuntimeError("test server did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="session")
def driver():
    webdriver = pytest.importorskip("selenium.webdriver")
    from selenium.webdriver.chrome.service import Service

    options = webdriver.ChromeOptions()
    for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--window-size=1280,900"):
        options.add_argument(arg)
    if os.getenv("CHROME_BINARY"):
        options.binary_location = os.environ["CHROME_BINARY"]
    service = Service(executable_path=os.environ["CHROMEDRIVER"]) if os.getenv("CHROMEDRIVER") else None
    drv = webdriver.Chrome(options=options, service=service)
    yield drv
    drv.quit()


@pytest.fixture
def page(driver, base_url, model):
    """A fresh page with empty localStorage and an empty call log."""
    driver.get(base_url)
    driver.execute_script("localStorage.clear();")
    driver.get(base_url)
    model.calls.clear()
    return driver
