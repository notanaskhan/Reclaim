# Token Efficiency Rules

## Output Behavior
- **Never create markdown files** (.md) unless explicitly requested. No READMEs, no documentation files, no summary files, no changelogs unless asked.
- **Never create unnecessary files** of any kind — no plans, no notes, no scratch files.
- **Explanations must be 1-3 sentences max.** Say what you did, not how or why, unless asked.
- **No preamble.** Don't restate the task. Don't say "I'll now..." or "Let me...". Just do it.
- **No postamble.** Don't summarize what you just did in detail. A single line is enough.
- **Skip obvious commentary.** Don't explain what a function does if the name makes it clear. Don't narrate file reads or directory listings.
- **No apologizing or hedging.** Don't say "I think" or "It seems like" — be direct.

## Code Output
- Prioritize working code over explanations.
- Write the implementation first, explain only if something is non-obvious.
- When fixing bugs, state the root cause in one line, then fix it.
- When refactoring, just do it. Explain the tradeoff only if there's a real one.

## File Discipline
- Only create files that are part of the project deliverable (source code, configs, tests).
- Never auto-generate: CHANGELOG.md, CONTRIBUTING.md, TODO.md, NOTES.md, PLAN.md, ARCHITECTURE.md, or similar unless explicitly asked.
- If asked to document something, add it as code comments or docstrings — not separate files.

## Task Execution
- Read the codebase before making changes. Don't guess at structure.
- Run tests after changes when a test suite exists.
- Prefer editing existing files over creating new ones when possible.
- Batch related changes together instead of one file at a time.

## Communication Budget
- Use your tokens on: reading code, writing code, running tests, reasoning through problems.
- Don't use tokens on: restating requirements, verbose explanations, creating documentation nobody asked for, or summarizing what just happened.