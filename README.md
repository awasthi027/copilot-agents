<h1 align="center">🚀 copilot-agent</h1>
<p align="center"><i>Copilot CLI agents that help developers increase productivity and handle repeated tasks.</i></p>

<p align="center">
  <a href="https://buymeacoffee.com/awasthi027">
    <img src="https://img.shields.io/badge/☕_Buy_Me_a_Coffee-Support_My_Work-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black" alt="Buy Me a Coffee"/>
  </a>
  <a href="https://medium.com/@awasthi027.ashish">
    <img src="https://img.shields.io/badge/Medium-Follow_Me-000000?style=for-the-badge&logo=medium&logoColor=white" alt="Medium"/>
  </a>
</p>

<p align="center">
  ☕ <b>Enjoying these agents?</b> Every agent here comes from late-night experiments and plenty of coffee.<br/>
  If something saved you time or sparked an idea, a coffee keeps the experiments coming. ✨<br/>
  <b>Totally optional, always appreciated. Thanks for stopping by and happy coding! ❤️</b>
</p>

<p align="center">
  📝 <b>Like what you see?</b> <a href="https://medium.com/@awasthi027.ashish">Follow me on Medium</a> for more articles, tips and experiments with Copilot agents.
</p>

## Run the agents from the terminal (GitHub Copilot CLI)

### Step 1 — Prerequisites
- macOS / Linux / Windows with a terminal
- Node.js **22+** and npm **10+** (`node -v`, `npm -v`)
- An active **GitHub Copilot** license (Individual, Business or Enterprise)

### Step 2 — Install GitHub Copilot CLI
```bash
# Option A: npm (all platforms)
npm install -g @github/copilot

# Option B: Homebrew (macOS / Linux)
brew install copilot-cli

# Verify the installation
copilot --version
```

### Step 3 — Log in with your Copilot license
```bash
# Start Copilot CLI (first launch asks you to trust the folder)
copilot

# Inside the Copilot CLI prompt, sign in with your GitHub account
/login
```
Follow the device-code link shown in the terminal, authorise in the browser,
then return to the terminal. Use `/user` to confirm the signed-in account.

### Step 4 — Clone this repo and open it in Copilot CLI
```bash
git clone <this-repo-url> copilot-agents
cd copilot-agents        # or your app repo that contains this .github folder
copilot
```

### Step 5 — Run an agent
Option A — install the prompts as custom agents (one time), then pick one:
```bash
mkdir -p ~/.copilot/agents
for f in .github/prompts/*.md; do
  name=$(basename "$f" .md); name=${name%.prompt}
  cp "$f" ~/.copilot/agents/"$name".agent.md
done

copilot --agent crash-log-analyzer      # start directly with an agent
# or inside Copilot CLI:  /agent  -> select the agent from the list
```

Option B — run a prompt file directly without installing:
```bash
copilot
# then type in the Copilot CLI prompt:
Follow the instructions in @.github/prompts/crash-log-analyzer.md
```

Useful commands inside Copilot CLI: `/agent` (choose agent), `/skills` (list
skills from `.github/skills`), `/model` (switch model), `/help`, `/exit`.

## Available agents (`.github/prompts`)

| Agent prompt | Purpose |
|---|---|
| `brd-reviewer.md` | Asks for a BRD path (.docx / .pdf / .md / .txt / .doc / .rtf), summarises it and classifies each requirement as 🟢 Go ahead, 🟡 Clarify or 🔴 Needs elaboration. Produces customer-ready questions plus gaps, conflicts and next steps. |
| `StoreReviewPulse.prompt.md` | Collects App Store and Google Play reviews for a chosen period. Summarises user pulse, critical issues, suggestions and feature requests. |
| `crash-log-analyzer.md` | Parses and symbolicates an iOS `.ips` / `.crash` log from `~/Downloads`. Reports crash location, category, likely root cause with a fix, and device environment. |
| `run-unit-tests.md` | Finds production code changed on the branch and runs only the unit/UI tests covering it. Reports changed-line coverage (unit, UI, overall) and total time taken. |
| `swift-code-reviewer.md` | Reviews Swift/SwiftUI changes against repo standards (MVVM, function ≤20 lines, line ≤100 chars). Flags dead code, naming issues and deprecated APIs with concrete fixes; used by the pre-push hook. |

### Supporting skills (`.github/skills`)
| Skill | Purpose |
|---|---|
| `new-code-coverage` | Step-by-step procedure and commands used by `run-unit-tests`. Measures coverage only for added/modified lines. |
| `swift-code-review` | Review procedure and output format used by `swift-code-reviewer`. Defines the rule checklist and blocking vs advisory findings. |
