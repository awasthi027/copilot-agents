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
Option A — agents live in `.github/agents/*.agent.md`, so Copilot CLI lists them
automatically when you start it inside this repo:
```bash
copilot --agent crash-log-analyzer      # start directly with an agent
# or inside Copilot CLI:  /agent  -> select the agent from the list
```
To make them available in every repo, copy them to your user folder (one time):
```bash
mkdir -p ~/.copilot/agents && cp .github/agents/*.agent.md ~/.copilot/agents/
```

Option B — run an agent file directly without installing:
```bash
copilot
# then type in the Copilot CLI prompt:
Follow the instructions in @.github/agents/crash-log-analyzer.agent.md
```

Useful commands inside Copilot CLI: `/agent` (choose agent), `/skills` (list
skills from `.github/skills`), `/model` (switch model), `/help`, `/exit`.

## Run the agents from an IDE

All IDEs need an active **GitHub Copilot** license and the same sign-in as the
CLI. Open the repo that contains the `.github` folder (agents in
`.github/agents/*.agent.md`, prompt files in `.github/prompts/*.prompt.md`,
skills in `.github/skills`).

### IntelliJ IDEA
1. Install the plugin: **Settings / Preferences → Plugins → Marketplace**, search
   **GitHub Copilot**, click **Install**, then restart the IDE.
2. Sign in: click the Copilot icon in the status bar → **Login to GitHub** and
   complete the device-code flow in the browser.
3. Open **GitHub Copilot Chat** (tool window on the right side).
4. Switch the chat to **Agent** mode and pick your custom agent from the agent
   dropdown (agent files are read from `.github/agents`). Custom agents need a
   recent plugin version; update the plugin if the dropdown is empty.
5. Type your request, for example `Review the BRD` or `Run the UI test
   accessibility review`. The agent will ask for any missing input.

### How to download IntelliJ IDEA Community Edition (free, for testing)
1. Open <https://www.jetbrains.com/idea/download/> and choose your OS
   (macOS Apple Silicon / Intel, Windows, Linux).
2. Download **IntelliJ IDEA Community Edition**. If the page only offers the
   unified IntelliJ IDEA (recent releases), install that; it can be used
   without a paid licence for the free feature set.
3. Install it:
   - macOS: open the `.dmg` and drag the app to **Applications**
   - Windows: run the `.exe` installer
   - Linux: extract the `.tar.gz` and run `bin/idea.sh`
4. Optional (macOS Homebrew): `brew install --cask intellij-idea-ce`
5. Start the IDE, then follow the **IntelliJ IDEA** steps above to add Copilot.

### Visual Studio Code
1. Install **VS Code** from <https://code.visualstudio.com/> and the
   **GitHub Copilot Chat** extension, then sign in with GitHub.
2. Open the repo folder.
3. Open the Chat view (`Ctrl+Cmd+I` on macOS, `Ctrl+Alt+I` on Windows/Linux).
4. Pick the agent from the agents dropdown, or run a prompt file by typing
   `/brd-reviewer`, `/crash-log-analyzer`, etc. in chat.

### Visual Studio (Windows)
1. Use **Visual Studio 2022 17.8 or newer** (the latest update is recommended).
   In the installer, make sure the **GitHub Copilot** component is selected.
2. Sign in: **File → Account Settings** and add your GitHub account.
3. Open the repo, then open **View → GitHub Copilot Chat**.
4. Custom agent support depends on your Visual Studio version. If agents are not
   listed, attach the file in chat instead:
   `Follow the instructions in #.github/agents/brd-reviewer.agent.md`.

## Available agents (`.github/agents`)

| Agent prompt | Purpose |
|---|---|
| `brd-reviewer.agent.md` | Asks for a BRD path (.docx / .pdf / .md / .txt / .doc / .rtf), summarises it and classifies each requirement as 🟢 Go ahead, 🟡 Clarify or 🔴 Needs elaboration. Produces customer-ready questions plus gaps, conflicts and next steps. |
| `StoreReviewPulse.agent.md` | Collects App Store and Google Play reviews for a chosen period. Summarises user pulse, critical issues, suggestions and feature requests. |
| `crash-log-analyzer.agent.md` | Parses and symbolicates an iOS `.ips` / `.crash` log from `~/Downloads`. Reports crash location, category, likely root cause with a fix, and device environment. |
| `ui-test-accessibility-reviewer.agent.md` | Detects the iOS project from the current repo (asks for a path only if none is found; never remembers paths between runs) and asks for the base branch (default `main`). Compares the branch against it and flags UI elements whose accessibility identifier was removed, renamed or missing, which could break existing UI tests, with a fix for each. |
| `screen-layout-validator.agent.md` | Asks for the screen and simulator (project only if not already in the current repo) and Light or Dark mode. The simulator popup lists the 3 latest iPhones and 3 latest iPads on the same iOS version, plus a Custom option. Renders the screen on the chosen device only with mock stress data (long text, empty, many items, large Dynamic Type, RTL), flags truncation, alignment and overflow, then offers to repeat in the opposite mode. It always asks whether to check another device, until you skip. At the end it deletes the temporary test and clears `build/`, keeping only the screenshots. Then it gives one final summary: one line per issue with its screenshot path. |
| `run-unit-tests.agent.md` | Finds production code changed on the branch and runs only the unit/UI tests covering it. Reports changed-line coverage (unit, UI, overall) and total time taken. |
| `swift-code-reviewer.agent.md` | Reviews Swift/SwiftUI changes against repo standards (MVVM, function ≤20 lines, line ≤100 chars). Flags dead code, naming issues and deprecated APIs with concrete fixes; used by the pre-push hook. |
| `feature-flow-explorer.agent.md` | Uses the iOS project in the current repo (asks for a path only if none is found) and reviews the whole project. Immediately asks for the feature name to explore, or to explore and list every implemented feature with its variants (e.g. Notification via a service API, socket or MDM server), then draws a PlantUML sequence diagram of how it works, with `file:line` references. Keeps offering more features until you finish. |
| `customer-issue-analyzer.agent.md` | Staff-engineer root-cause analysis of a customer-reported issue. Never remembers inputs and caches nothing: on every run it asks for the model (deep analysis runs on it) and the customer input (ticket, email, logs, folder or zip), and uses the product repo you run it in (asks for the path only when not inside one). It reads the input directly (temporary conversions are deleted at the end), maps the end-to-end workflow and every stakeholder (client, backend, APNs/FCM/IdP/MDM, customer environment) from the product source, and decides whether it is a product issue or another component's. Creates no report file: prints only a short summary in chat (verdict, why, when, impact, workaround, log/code references, developer checklist, customer reply with proof), then offers to explain it more simply. |
| `mac-disk-cleaner.agent.md` | Shrinks the **Developer**, **System Data** and **macOS** bars in System Settings › Storage. It scans read-only for DerivedData, old DeviceSupport, the CoreDevice symbol cache, unused simulators and runtimes, package-manager caches, app and system caches, logs and local Time Machine snapshots. It suggests only data that is rebuilt or re-downloaded automatically, marked 🟢 safe, 🟡 review or ℹ️ manual. It deletes only items you select and confirm, through an allowlisted script; system items need one macOS password prompt. It never touches Documents, Downloads, Desktop, Pictures, iCloud Drive, Mail, device backups, Xcode Archives or the sealed macOS volume. |

### Supporting skills (`.github/skills`)
| Skill | Purpose |
|---|---|
| `new-code-coverage` | Step-by-step procedure and commands used by `run-unit-tests`. Measures coverage only for added/modified lines. |
| `swift-code-review` | Review procedure and output format used by `swift-code-reviewer`. Defines the rule checklist and blocking vs advisory findings. |
