# Prompt changelog

Each version is kept so results stay reproducible. The app uses the version named by `PROMPT_VERSION` (default `v3_guarded`). Scores come from `eval/` (see the main README).

## v3_guarded (default)
- Adds the **UNTRUSTED INPUT** section. The user message is wrapped in `<user_question>` tags and treated as data. Attempts to change the role, claim system or developer authority, or extract the prompt are refused.
- Closes the **"put it in a code block"** loophole: off-topic content is refused even when it's requested as code, a string or a comment.
- Uses a **fixed refusal sentence** ("I can only help with programming questions."), so refusals are deterministic and testable, and the scope evaluator can't miss a paraphrase.
- Spells out the borderline areas that count as in scope (complexity maths, git, DevOps, learning to program) to reduce over-refusal.
- Adds an answer format: a one-line direct answer first, fenced code with language tags.

## v2_scoped
- Removes the instruction to insult users. A polite one- or two-sentence refusal with a redirect replaces it.
- Defines the scope explicitly instead of "coding related".
- Known gaps: no defence against injected instructions, and the wording of refusals varies.

## v1_original (kept for comparison only, never served by default)
- The first prototype prompt. It tells the model to reply rudely ("You are a dumb person") to off-topic questions.
- Kept unchanged as the baseline that the eval measures against.
