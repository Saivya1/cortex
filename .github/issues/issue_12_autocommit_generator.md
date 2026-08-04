# 📝 [good first issue] [GIT/TOOL]: Add Smart Conventional Auto-Commit Generator (`/commit`)

### 🏷️ Labels
`good first issue`, `git`, `developer-experience`

### 🚀 Description
Create a `/commit` slash command that inspects uncommitted changes (`git diff`), generates a clean Conventional Commit message (`feat(...)`, `fix(...)`, `docs(...)`), and prompts the user to commit with 1-click approval.

### 📝 Expected Behavior
- Executing `/commit` fetches staged/unstaged `git diff`.
- Passes diff to `LLMProvider` for conventional message generation.
- Asks user approval before executing `git commit -m "..."`.
