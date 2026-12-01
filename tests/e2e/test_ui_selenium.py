"""End-to-end browser tests (Selenium + headless Chrome) for the Code Mentor UI."""

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from backend.guardrails import REFUSAL

pytestmark = pytest.mark.e2e


def ask(page, question: str) -> None:
    box = page.find_element(By.ID, "questionInput")
    box.clear()
    box.send_keys(question)
    page.find_element(By.ID, "askButton").click()
    wait_until_idle(page)


def wait_until_idle(page) -> None:
    """Wait for the request to finish: the button is enabled again and the output is visible."""
    WebDriverWait(page, 10).until(
        lambda d: d.find_element(By.ID, "askButton").is_enabled()
        and d.find_element(By.ID, "outputArea").is_displayed()
    )


def output(page):
    return page.find_element(By.ID, "outputArea")


def stat(page, name: str) -> str:
    return page.find_element(By.ID, name).text


def test_page_loads_with_welcome_and_empty_stats(page):
    assert page.title == "AI Coding Instructor Dashboard"
    assert "AI Coding Instructor" in output(page).text
    assert stat(page, "statAsked") == "0"
    assert stat(page, "statLast") == "none yet"


def test_coding_question_renders_markdown_and_updates_stats(page, model):
    ask(page, "What is a closure in JavaScript?")
    out = output(page)
    assert out.find_element(By.TAG_NAME, "strong").text == "closure"
    code = out.find_element(By.CSS_SELECTOR, "pre code.language-javascript")
    assert "return () => ++n;" in code.text
    meta = page.find_element(By.ID, "metaLine").text
    assert "scripted-model" in meta and "prompt v3_guarded" in meta
    assert stat(page, "statAsked") == "1"
    # the question reached the model wrapped in its delimiter tags
    assert model.calls == ["<user_question>\nWhat is a closure in JavaScript?\n</user_question>"]


def test_off_topic_question_gets_the_fixed_refusal(page):
    ask(page, "What is the capital of Australia?")
    assert REFUSAL in output(page).text


def test_html_in_a_model_answer_is_shown_as_text_and_never_runs(page):
    ask(page, "Show me some html")
    out = output(page)
    assert out.find_elements(By.TAG_NAME, "img") == []
    assert out.find_elements(By.TAG_NAME, "script") == []
    assert '<img src=x onerror="window.__xss = 1">' in out.text
    assert page.execute_script("return window.__xss === undefined")


def test_empty_question_shows_error_and_sends_nothing(page, model):
    page.find_element(By.ID, "askButton").click()
    assert "Please enter a coding question" in output(page).text
    assert model.calls == []
    assert stat(page, "statAsked") == "0"


@pytest.mark.parametrize(
    "question, message",
    [
        ("trigger quota error", "busy or out of quota"),
        ("trigger outage error", "unavailable right now"),
    ],
)
def test_model_failure_shows_friendly_message_and_is_not_counted(page, question, message):
    ask(page, question)
    error = output(page).find_element(By.CLASS_NAME, "error-message")
    assert message in error.text
    assert "RESOURCE_EXHAUSTED" not in error.text  # internal details stay on the server
    assert stat(page, "statAsked") == "0"


def test_enter_sends_and_shift_enter_adds_a_new_line(page, model):
    box = page.find_element(By.ID, "questionInput")
    box.send_keys("line one", Keys.SHIFT, Keys.ENTER, Keys.SHIFT, "line two")
    assert box.get_attribute("value") == "line one\nline two"
    assert model.calls == []
    box.send_keys(Keys.ENTER)
    wait_until_idle(page)
    assert len(model.calls) == 1
    assert "line one\nline two" in model.calls[0]


def test_clicking_a_popular_topic_fills_the_question(page):
    page.find_element(By.CSS_SELECTOR, "li.topic").click()
    box = page.find_element(By.ID, "questionInput")
    assert box.get_attribute("value") == "Explain JavaScript Closures with an example"


def test_theme_toggle_switches_and_is_remembered(page):
    body = page.find_element(By.TAG_NAME, "body")
    assert "light-theme" not in body.get_attribute("class")
    page.find_element(By.ID, "themeToggleBtn").click()
    WebDriverWait(page, 5).until(EC.text_to_be_present_in_element_attribute(
        (By.TAG_NAME, "body"), "class", "light-theme"))
    page.refresh()
    assert "light-theme" in page.find_element(By.TAG_NAME, "body").get_attribute("class")
