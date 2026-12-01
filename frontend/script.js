// The browser never sees an API key: it calls our backend (/api/ask), which holds the key.
const { renderMarkdown, escapeHtml } = window.CodeMentorRender;

const questionInput = document.getElementById('questionInput');
const askButton = document.getElementById('askButton');
const outputArea = document.getElementById('outputArea');
const loadingIndicator = document.getElementById('loadingIndicator');
const themeToggleBtn = document.getElementById('themeToggleBtn');
const metaLine = document.getElementById('metaLine');

// --- localStorage helpers (storage can be unavailable, e.g. in private mode) ---
const store = {
    get(key, fallback) {
        try { const v = localStorage.getItem(key); return v === null ? fallback : v; } catch { return fallback; }
    },
    set(key, value) {
        try { localStorage.setItem(key, value); } catch { /* ignore */ }
    },
};

// --- Theme ---
const setTheme = (theme) => {
    document.body.classList.toggle('light-theme', theme === 'light');
    themeToggleBtn.setAttribute('title', theme === 'light' ? 'Switch to Dark Mode' : 'Switch to Light Mode');
    store.set('theme', theme);
};
themeToggleBtn.addEventListener('click', () => {
    setTheme(store.get('theme', 'dark') === 'dark' ? 'light' : 'dark');
});

// --- Personal stats (real numbers from this browser, not placeholders) ---
const today = () => new Date().toISOString().slice(0, 10);

function updateStats(question) {
    if (question) {
        store.set('asked', String(Number(store.get('asked', '0')) + 1));
        const last = store.get('lastDay', '');
        const yesterday = new Date(Date.now() - 86400000).toISOString().slice(0, 10);
        let streak = Number(store.get('streak', '0'));
        if (last !== today()) streak = last === yesterday ? streak + 1 : 1;
        store.set('streak', String(streak));
        store.set('lastDay', today());
        store.set('lastQuestion', question.slice(0, 40));
    }
    document.getElementById('statAsked').textContent = store.get('asked', '0');
    document.getElementById('statStreak').textContent = store.get('streak', '0');
    document.getElementById('statLast').textContent = store.get('lastQuestion', 'none yet');
}

function showError(message) {
    outputArea.innerHTML = `<div class="error-message"><i class="fas fa-exclamation-circle"></i> ${escapeHtml(message)}</div>`;
}

// --- Ask ---
async function ask() {
    const question = questionInput.value.trim();
    if (!question) {
        showError('Please enter a coding question.');
        return;
    }
    outputArea.style.display = 'none';
    loadingIndicator.style.display = 'block';
    metaLine.textContent = '';
    askButton.disabled = true;
    askButton.querySelector('span').textContent = 'Thinking...';

    try {
        const response = await fetch('/api/ask', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question }),
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            const detail = Array.isArray(data.detail) ? 'Your question is empty or too long.' : data.detail;
            throw new Error(detail || `Request failed (HTTP ${response.status}).`);
        }
        outputArea.innerHTML = renderMarkdown(data.answer);
        metaLine.innerHTML =
            `<span class="badge">${escapeHtml(data.model)}</span>` +
            `<span class="badge">prompt ${escapeHtml(data.prompt_version)}</span>` +
            (data.filtered && data.filtered.length ? '<span class="badge">safety filter applied</span>' : '');
        updateStats(question);
    } catch (error) {
        showError(error.message || 'Something went wrong.');
    } finally {
        askButton.disabled = false;
        askButton.querySelector('span').textContent = 'Ask Instructor';
        loadingIndicator.style.display = 'none';
        outputArea.style.display = 'block';
    }
}

askButton.addEventListener('click', ask);
questionInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        ask();
    }
});

// Clicking a popular topic fills in a question.
document.querySelectorAll('.topic').forEach((item) => {
    item.addEventListener('click', () => {
        questionInput.value = item.dataset.question;
        questionInput.focus();
    });
});

document.addEventListener('DOMContentLoaded', () => {
    setTheme(store.get('theme', 'dark'));
    updateStats();
});
