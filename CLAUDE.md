# CLAUDE.md

Rules for working on this project.

1. **Explain every file in simple English.** When you create or change a file, say what it does in plain words.
2. **Never put API keys in code.** Keys go in a `.env` file only. `.env` is never committed to git.
3. **Work in small steps.** Make one small change, check it, then move on.
4. **Use Python.**
5. **Use the cheapest Claude model (Haiku) by default.** Model ID: `claude-haiku-5-5`. Use a bigger model only if the user asks.
