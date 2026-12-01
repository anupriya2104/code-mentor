/**
 * Safe Markdown renderer for model output.
 *
 * Model output is untrusted: a prompt-injected reply could contain <script> or
 * <img onerror=...>. So EVERYTHING is HTML-escaped first, and only then are a
 * few Markdown constructs turned into tags. No raw HTML from the model can
 * reach the page.
 */
(function (root) {
    'use strict';

    function escapeHtml(text) {
        return String(text)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function renderMarkdown(text) {
        let html = escapeHtml(text);
        const blocks = [];
        const stash = (fragment) => `\u0000${blocks.push(fragment) - 1}\u0000`;

        // Fenced code blocks first, so nothing inside them is touched again.
        html = html.replace(/```([\w+-]*)[^\n]*\n([\s\S]*?)```/g, (m, lang, code) => {
            const cls = lang ? ` class="language-${lang}"` : '';
            return stash(`<pre><code${cls}>${code.replace(/\n$/, '')}</code></pre>`);
        });
        html = html.replace(/`([^`\n]+)`/g, (m, code) => stash(`<code>${code}</code>`));

        html = html.replace(/^### (.*)$/gm, '<h3>$1</h3>');
        html = html.replace(/^## (.*)$/gm, '<h2>$1</h2>');
        html = html.replace(/^# (.*)$/gm, '<h2>$1</h2>');
        html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');

        // Lists: consecutive "- item" / "* item" / "1. item" lines become one list.
        html = html.replace(/(^[ \t]*[-*] .*(?:\n[ \t]*[-*] .*)*)/gm, (block) =>
            '<ul>' + block.split('\n').map(l => `<li>${l.replace(/^[ \t]*[-*] /, '')}</li>`).join('') + '</ul>');
        html = html.replace(/(^[ \t]*\d+\. .*(?:\n[ \t]*\d+\. .*)*)/gm, (block) =>
            '<ol>' + block.split('\n').map(l => `<li>${l.replace(/^[ \t]*\d+\. /, '')}</li>`).join('') + '</ol>');

        // Paragraphs for remaining plain lines.
        html = html.split('\n').map(line => {
            const t = line.trim();
            if (!t || /^<(h\d|ul|ol|pre)/.test(t) || /^\u0000\d+\u0000$/.test(t)) return t;
            return `<p>${t}</p>`;
        }).join('');

        return html.replace(/\u0000(\d+)\u0000/g, (m, i) => blocks[Number(i)]);
    }

    const api = { escapeHtml, renderMarkdown };
    if (typeof module !== 'undefined' && module.exports) module.exports = api;
    else root.CodeMentorRender = api;
})(this);
