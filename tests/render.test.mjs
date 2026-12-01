// node --test tests/
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { renderMarkdown, escapeHtml } = require('../frontend/render.js');

test('model output cannot inject HTML or scripts', () => {
  const evil = 'Hi <img src=x onerror="alert(1)"> <script>alert(2)</script>';
  const html = renderMarkdown(evil);
  assert.ok(!html.includes('<img'));
  assert.ok(!html.includes('<script'));
  assert.ok(html.includes('&lt;img'));
});

test('code blocks are escaped and keep their language', () => {
  const html = renderMarkdown('```html\n<div class="a">x</div>\n```');
  assert.equal(html, '<pre><code class="language-html">&lt;div class=&quot;a&quot;&gt;x&lt;/div&gt;</code></pre>');
});

test('markdown inside code blocks is left alone', () => {
  const html = renderMarkdown('```python\n# not a heading\nx = a**b**c\n```');
  assert.ok(!html.includes('<h'));
  assert.ok(!html.includes('<strong>'));
});

test('headings, bold, inline code and lists render', () => {
  const html = renderMarkdown('## Title\nUse **bold** and `x<y`\n- one\n- two\n1. first\n2. second');
  assert.ok(html.includes('<h2>Title</h2>'));
  assert.ok(html.includes('<strong>bold</strong>'));
  assert.ok(html.includes('<code>x&lt;y</code>'));
  assert.ok(html.includes('<ul><li>one</li><li>two</li></ul>'));
  assert.ok(html.includes('<ol><li>first</li><li>second</li></ol>'));
});

test('a language tag cannot smuggle attributes', () => {
  const html = renderMarkdown('```js" onclick="alert(1)\ncode\n```');
  assert.ok(!html.includes('onclick="'));
});

test('escapeHtml escapes quotes too', () => {
  assert.equal(escapeHtml(`"'<>&`), '&quot;&#39;&lt;&gt;&amp;');
});
