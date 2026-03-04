# Research Overview: Coding Agent Built-in Tools and Capabilities

## Research Question

What tools are available in major coding agent frameworks -- specifically OpenAI Codex CLI, Google ADK, Claude Code, GitHub Copilot, Cursor, Aider, Devin, Windsurf, and the OpenAI Agents SDK? What built-in tools does each provide (file reading, file writing, shell execution, web browsing, code search, etc.), and what permission/safety models govern tool usage?

**Perspective**: Comprehensive inventory and comparison of tool capabilities across the coding agent ecosystem, for informing the design of a new agent framework.

## Executive Summary

The coding agent ecosystem in early 2026 has converged on a remarkably consistent set of core tools, while diverging significantly in safety models, extensibility approaches, and specialized capabilities.

Every major coding agent provides the same foundational trio: **file operations** (read, write, edit/patch), **shell/terminal execution**, and **code search** (typically via ripgrep or semantic search). Beyond this core, agents differentiate through web search, browser automation, image understanding, notebook editing, task planning, and multi-agent coordination.

The most significant architectural divide is in the **safety and permission model**. OpenAI Codex CLI implements the most sophisticated sandbox with OS-level enforcement (Landlock+seccomp on Linux, Seatbelt on macOS, Windows Sandbox) combined with a layered approval policy. Claude Code uses a tool-level permission system with hooks and approval prompts. Cursor and GitHub Copilot rely on IDE-integrated approval flows. Devin runs in fully isolated cloud containers. Google ADK, being a framework rather than a coding agent, delegates safety to the application layer.

Extensibility has standardized around the **Model Context Protocol (MCP)**, which is now supported by Codex CLI, Claude Code, Google ADK, Cursor, GitHub Copilot CLI, and Amazon Q Developer. This enables any agent to connect to arbitrary external tool servers.

## Methodology

- **Sources Analyzed**: 30+ web sources including official documentation, GitHub repositories, developer guides, prompting guides, and technical blog posts
- **Source Type**: Reputable web sources (official docs, framework repositories, developer blogs)
- **Publication Range**: 2024 -- March 2026
- **Source Breakdown**: Official documentation (15), GitHub repositories (5), developer/tech blogs (8), comparison articles (4)
- **Access Notes**: All sources were publicly accessible. Codex CLI system prompt was available via the open-source GitHub repository.

---

## 1. OpenAI Codex CLI -- Detailed Tool Inventory

OpenAI Codex CLI is an open-source, Rust-based coding agent that runs locally in the terminal. It is powered by GPT-5.3-Codex. The agent has access to the following built-in tools:

### 1.1 Core Tools

| Tool | Description | Parameters |
|------|-------------|------------|
| **`apply_patch`** | Edits files using a unified diff format with `*** Begin Patch` / `*** End Patch` markers. The model has been specifically post-trained to excel at this format. Can create, update, and delete files. | `command` (array with patch content) |
| **`shell` / `shell_command`** | Runs a shell command and returns output. Invoked via the system shell (PowerShell on Windows, bash/zsh on Unix). | `command` (string), `workdir`, `timeout`, `escalated_permissions` (bool) |
| **`read_file`** | Reads file contents from disk. Preferred over using `cat` via shell. | `file_path` |
| **`list_dir`** | Enumerates directory contents. Used for exploring repository structure. | `directory_path` |
| **`glob_file_search`** | Searches for files matching glob patterns. | `pattern` |
| **`exec_command`** | Launches a long-lived PTY session for streaming output, REPLs, or interactive sessions. Available in codex-cli specifically. | `command`, `workdir` |
| **`write_stdin`** | Feeds additional keystrokes or polls output for an existing `exec_command` session. | `session_id`, `input` |
| **`update_plan`** | Task/TODO management tool. Maintains a plan with steps and statuses (`pending`, `in_progress`, `completed`). Guidelines limit steps to 5-7 words each with exactly one `in_progress` step at a time. | `steps` (array with status) |
| **`view_image`** | Attaches a local image by filesystem path to the conversation context for the current turn. | `file_path` |
| **`web_search`** | Built-in first-party web search tool. Operates in "cached" mode by default (accessing pre-indexed results) to reduce prompt injection exposure. Can be switched to live mode. | `query` |

### 1.2 Additional Capabilities

- **Code Review Agent**: A separate reviewer agent that analyzes diffs against base branches, uncommitted changes, or specific commits (invoked via `/review` slash command).
- **Multi-Agent Workflows**: Experimental support for parallelizing larger tasks across configured agent roles.
- **Image Input**: Can accept screenshots and design specs as input.
- **Cloud Integration**: Can launch and manage Codex Cloud tasks from the terminal.
- **MCP Integration**: Supports STDIO and streaming HTTP MCP servers configured in `~/.codex/config.toml`. MCP tools are exposed alongside built-in tools.
- **AGENTS.md**: Repository-level configuration files that customize agent behavior per project.

### 1.3 System Prompt Guidance

The Codex CLI system prompt (available in the open-source repo at `codex-rs/core/prompt.md`) instructs the agent to:
- Prefer `read_file` over `cat`, and `rg` (ripgrep) over `grep` for searching
- Use `apply_patch` exclusively (never `applypatch` or `apply-patch` variants)
- Keep going until the query is completely resolved before yielding
- Follow existing codebase patterns
- Fix root causes rather than applying surface patches

### 1.4 Sandbox and Permission Model

Codex CLI implements a **dual-layer security model**:

**Layer 1 -- OS-Level Sandbox** (what the agent *can* do technically):

| Platform | Technology | Default Behavior |
|----------|-----------|-----------------|
| macOS | Seatbelt policies via `sandbox-exec` | Workspace-write mode |
| Linux | Landlock + seccomp (optional bubblewrap) | Workspace-write mode |
| Windows | Windows Sandbox (elevated/unelevated) | Block writes outside working folder |
| Codex Cloud | Isolated OpenAI-managed containers | Two-phase: setup (network) then agent (offline) |

**Sandbox Modes**:
- `workspace-write` (default): Writes restricted to the active workspace, network disabled
- `read-only`: No file writes permitted
- `danger-full-access`: Unrestricted (requires explicit opt-in)

**Layer 2 -- Approval Policy** (when the agent must ask before acting):

| Policy | Behavior |
|--------|----------|
| `suggest` | Agent suggests actions, user must approve all |
| `auto-edit` | Auto-executes file edits, asks for shell commands |
| `full-auto` | Executes everything without asking |
| `untrusted` | Only known-safe read operations run automatically; mutations require approval |
| `never` | Disables all approval prompts (sandbox still enforced) |

**Protected Paths**: `.git`, `.agents/`, and `.codex/` directories are always read-only regardless of sandbox mode.

**Network Access**: Disabled by default. Can be enabled via configuration:
```toml
[sandbox_workspace_write]
network_access = true
```

**Destructive Tool Calls**: MCP/app tool calls marked as "destructive" always require approval, even in full-access mode.

### 1.5 Slash Commands

| Command | Purpose |
|---------|---------|
| `/permissions` | Set what Codex can do without asking |
| `/review` | Ask Codex to review your working tree |
| `/diff` | Show Git diff including untracked files |
| `/compact` | Summarize conversation to free tokens |
| `/mcp` | List configured MCP tools |
| `/mention` | Attach a file to the conversation |
| `/model` | Choose active model and reasoning effort |
| `/plan` | Switch to plan mode |
| `/agent` | Switch active agent thread |
| `/fork` | Fork conversation into a new thread |
| `/resume` | Resume a saved conversation |
| `/init` | Generate an AGENTS.md scaffold |
| `/ps` | Show background terminals and output |
| `/apps` | Browse apps/connectors for prompt insertion |
| `/status` | Display session config and token usage |

---

## 2. Claude Code -- Detailed Tool Inventory

Claude Code is Anthropic's CLI-based coding agent. It provides 15 built-in tools:

### 2.1 Core Tools

| Tool | Description | Key Parameters |
|------|-------------|---------------|
| **`Read`** | Reads file contents with line numbers. Supports text files (with pagination for large files), images (displayed visually), PDFs (with page selection), and Jupyter notebooks. | `file_path`, `offset`, `limit`, `pages` |
| **`Edit`** | Performs exact string replacements within files. Requires a prior `Read` of the file. Fails if `old_string` is not unique. | `file_path`, `old_string`, `new_string`, `replace_all` |
| **`Write`** | Creates new files or completely overwrites existing ones. Requires a prior `Read` for existing files. | `file_path`, `content` |
| **`Bash`** | Executes shell commands in a persistent bash session. Working directory persists between calls. | `command`, `timeout`, `run_in_background` |
| **`BashOutput`** | Retrieves output from running or completed background shell sessions. | `session_id` |
| **`KillShell`** | Terminates running background bash sessions. | `session_id` |
| **`Glob`** | Fast file pattern matching (e.g., `**/*.js`). Returns paths sorted by modification time. | `pattern`, `path` |
| **`Grep`** | Content search built on ripgrep. Supports regex, file type filtering, glob filtering, multiline matching, and context lines. | `pattern`, `path`, `glob`, `type`, `output_mode`, `-A`, `-B`, `-C` |
| **`NotebookEdit`** | Modifies Jupyter notebook cells. Supports replace, insert, and delete operations on code or markdown cells. | `notebook_path`, `new_source`, `cell_type`, `edit_mode` |
| **`WebFetch`** | Fetches content from a URL, converts HTML to markdown, and processes it with an AI model. Includes 15-minute cache. Cannot access authenticated URLs. | `url`, `prompt` |
| **`WebSearch`** | Searches the web for current information beyond knowledge cutoff. Returns formatted search results with links. | `query`, `allowed_domains`, `blocked_domains` |
| **`TodoWrite`** | Creates and manages structured task lists for tracking progress. Tasks have `pending`, `in_progress`, and `completed` states. | `todos` (array) |
| **`Task`** | Launches specialized sub-agents for complex, multi-step tasks requiring autonomous work. | Task description and context |
| **`ExitPlanMode`** | Exits plan mode after presenting an implementation strategy. | -- |
| **`SlashCommand`** | Executes available slash commands within conversations. | `skill` name, optional `args` |

### 2.2 Permission Model

Claude Code uses a **tool-level permission system**:
- Certain tools (Read, Glob, Grep, WebSearch) execute without asking permission
- File-modifying tools (Edit, Write) and shell execution (Bash) require user approval on first use or for sensitive operations
- Permission grants can be scoped to the session or persisted
- Users configure approval behavior through the CLI settings
- WebFetch explicitly cannot access authenticated or private URLs (must use specialized tools via MCP)

### 2.3 Notable Design Choices

- **Edit over Write**: The system strongly prefers `Edit` (string replacement) over `Write` (full file overwrite) for modifying existing files, reducing the risk of data loss
- **Read-before-Edit**: `Edit` will fail if the file hasn't been `Read` first in the conversation, preventing blind edits
- **Background execution**: `Bash` supports `run_in_background` for long-running processes, with `BashOutput` for polling results
- **Multi-modal**: `Read` handles images, PDFs, and notebooks natively
- **Sub-agents**: The `Task` tool enables hierarchical agent composition for complex work

---

## 3. Google ADK (Agent Development Kit) -- Tool Inventory

Google ADK is an open-source framework (not a coding agent itself) for building AI agents. It provides a categorized tool ecosystem:

### 3.1 Built-in Tools

| Tool | Description |
|------|-------------|
| **`google_search`** | Connects agents to real-time internet data via Google Search. Grounding with Google Search for current information. |
| **`code_execution`** | Executes agent-generated code. Supports the Vertex AI Code Execution Sandbox API for safe execution. |
| **Vertex AI Search** | Retrieval from private enterprise documents and data repositories via indexed content. |
| **BigQuery Tool** | Query and analyze data in BigQuery. |
| **Artifact Service** | Store and load files/artifacts during agent execution. |

**Important limitation**: As of the latest documentation, only one built-in tool per root/single agent is supported, and no other tools of any type can be used within that same agent.

### 3.2 Tool Categories

- **Function Tools**: Custom Python/TypeScript/Go/Java functions decorated as tools
- **MCP Tools**: Model Context Protocol servers for external integrations
- **OpenAPI Tools**: Auto-generated tools from OpenAPI/Swagger specifications
- **Agent-as-Tool**: Use an entire agent as a callable tool for another agent
- **Third-Party Integrations**: LangChain tools, CrewAI tools, LlamaIndex tools

### 3.3 Agent Types

- **LLM Agents**: Dynamic routing via LLM decision-making
- **Workflow Agents**: Sequential, Parallel, and Loop patterns for predictable pipelines
- **Custom Agents**: Developer-defined implementations

### 3.4 Platform Capabilities

- Multi-language: Python, TypeScript, Go, Java
- Deployment: Local, Cloud Run, GKE, Vertex AI Agent Engine
- Streaming: Bidirectional audio and video
- State: Session handling with rewind, migration, and persistence
- Evaluation: Built-in framework with user simulation testing
- Observability: Logging, tracing, and visual web-based debugging UI

### 3.5 Safety Model

ADK delegates safety to the application layer. The framework provides:
- Code execution sandboxing via Vertex AI
- No built-in filesystem restrictions (application-dependent)
- Network access controlled by deployment environment

---

## 4. GitHub Copilot (Agent Mode & CLI) -- Tool Inventory

### 4.1 Agent Mode Tools (VS Code)

| Tool | Description |
|------|-------------|
| **`read_file`** | Read contents of files in the workspace |
| **`list_dir`** | List directory contents |
| **`apply_edit`** | Apply code edits to files |
| **`run_terminal`** | Execute terminal commands |
| **Codebase Search** | Semantic search across the workspace |
| **Compile/Lint Errors** | Read editor diagnostics for error detection and self-healing |

### 4.2 Copilot CLI (GA February 2026)

GitHub Copilot CLI became generally available as a full agentic development environment that plans, builds, reviews, and remembers across sessions.

### 4.3 Key Capabilities

- **Self-healing**: Monitors code edits and terminal output, iterates to fix issues automatically
- **Multi-file editing**: Copilot Edits applies changes across multiple files simultaneously
- **Next Edit Suggestions**: Proactively suggests the next edit based on change context
- **Package management**: Can install packages and suggest terminal commands
- **MCP Support**: Extensible via Model Context Protocol servers

### 4.4 Permission Model

- Agent mode runs within VS Code's sandboxed environment
- Terminal commands require user approval before execution
- File edits are shown as diffs for review before applying
- No OS-level sandbox enforcement (relies on IDE trust model)

---

## 5. Cursor -- Tool Inventory

### 5.1 Built-in Agent Tools

| Tool | Description |
|------|-------------|
| **Semantic Search** | Searches indexed codebase by meaning, not just exact matches |
| **Search Files and Folders** | Locates files by name, explores directories, finds keywords/patterns |
| **Read Files** | Reads file content intelligently; supports images (png, jpg, gif, webp, svg) |
| **Edit Files** | Suggests and auto-applies file edits |
| **Run Shell Commands** | Executes terminal commands with output monitoring |
| **Web** | Generates search queries and performs web searches |
| **Browser** | Controls a browser for screenshots, app testing, visual verification. Can navigate, interact with elements, and capture state. |
| **Fetch Rules** | Retrieves specific rules based on type and description |
| **Image Generation** | Produces visual content from text descriptions or reference images |
| **Ask Questions** | Enables agent to request clarification while continuing other work |

### 5.2 Key Capabilities

- **Parallel Agents**: Up to 8 AI agents running simultaneously
- **Mission Control**: Grid-view interface for managing multiple agent workflows
- **Browser Testing**: Embedded browser with DOM inspection tools for visual testing
- **No tool call limit**: Documentation states there is no limit on tool calls during a task
- **MCP Support**: Extensible via Model Context Protocol

### 5.3 Permission Model

- File edits shown as diffs for review
- Terminal commands sandboxed by default
- Browser interactions run within the IDE environment
- Approval required for potentially destructive operations

---

## 6. Devin -- Tool Inventory

### 6.1 Core Environment

Devin operates in a fully isolated cloud workspace with three primary tools:

| Tool | Description |
|------|-------------|
| **Code Editor** | Read and modify files in the persistent workspace |
| **Terminal** | Full terminal for environment setup, running tests, executing commands |
| **Browser** | Research, interact with web apps, test deployed applications |

### 6.2 Advanced Capabilities (Devin 2.2, February 2026)

- **GUI Interaction**: Can operate browsers, Figma, Photoshop, and other GUI applications through screen interaction
- **Interactive Planning**: Produces detailed plans before coding; users can edit, reorder, or approve steps
- **Devin Wiki**: Machine-generated software documentation
- **Devin Search**: Interactive search and answer engine for querying codebases
- **Devin Review**: Automated code review on every PR, identifying logic errors, edge cases, and style violations
- **Linear Integration**: Direct connection to Linear tickets for automated task pickup
- **Zapier/Make.com**: Workflow automation integrations

### 6.3 Safety Model

- **Full isolation**: Runs in cloud containers, completely separated from the user's local environment
- **PR-based workflow**: All changes are submitted as pull requests for human review
- **Plan approval**: Users can review and modify the execution plan before coding begins
- **Automated review**: Built-in code review catches issues before PRs reach the team

---

## 7. Aider -- Tool Inventory

### 7.1 Architecture

Aider is a Python-based CLI tool that connects LLMs to local Git repositories. Unlike other agents, Aider does not expose discrete "tools" to the model. Instead, it uses a specialized **edit format** system:

| Capability | Description |
|-----------|-------------|
| **File Reading** | Reads files added to the chat context (explicit `/add` or via repo map) |
| **File Editing** | Multiple edit formats: `whole` (full file rewrite), `diff` (unified diff), `udiff`, `editor-diff`, `editor-whole` |
| **Repo Map** | Automatically generates a map of the entire codebase for context |
| **Shell Commands** | Can execute terminal commands (with user approval) |
| **Linting** | Automatically lints code after changes and fixes detected issues |
| **Testing** | Runs test suites after changes and iterates on failures |
| **Web Page Reading** | Can add web pages to the chat context |
| **Image Input** | Can accept images in the chat |
| **Git Integration** | Automatically commits changes with sensible commit messages |

### 7.2 Key Design Differences

- **No discrete tool API**: Aider communicates with LLMs via structured edit formats rather than function-calling tool APIs
- **Git-native**: Every change is automatically committed, providing built-in undo/rollback
- **Model-agnostic**: Supports Claude, GPT-4o, DeepSeek, local models via Ollama, and many more
- **Lint-and-fix loop**: Automatically iterates when linters or tests fail

### 7.3 Permission Model

- User controls which files are "in chat" (editable) vs. read-only context
- Shell commands require user confirmation
- All changes are Git-committed, enabling easy rollback
- No OS-level sandbox; relies on user judgment and Git safety net

---

## 8. Windsurf (formerly Codeium) -- Tool Inventory

### 8.1 Core Tools (Cascade Agent)

| Capability | Description |
|-----------|-------------|
| **Codebase Understanding** | Deep indexing and understanding of the full codebase |
| **Multi-file Editing** | Autonomous multi-file edits via Cascade |
| **Terminal Commands** | Execute shell commands within the IDE |
| **Tab/Supercomplete** | Advanced code completion with multi-step suggestions |
| **Live Previews** | Real-time preview of web application changes |
| **App Deploys** | Netlify deployment integration directly from the IDE |

### 8.2 Permission Model

- IDE-integrated approval for file changes and terminal commands
- Changes shown as diffs for review
- No OS-level sandbox documented

---

## 9. OpenAI Agents SDK -- Tool Inventory

The Agents SDK is a framework (like ADK) rather than a coding agent, but provides important built-in tools:

### 9.1 Hosted OpenAI Tools (run on OpenAI servers)

| Tool | Description |
|------|-------------|
| **Web Search** | Search the web with cited results |
| **File Search** | Retrieve information from OpenAI Vector Stores; supports multiple file formats, query optimization, metadata filtering |
| **Code Interpreter** | Execute code in a sandboxed environment |
| **Image Generation** | Generate images from text descriptions |

### 9.2 Built-in Execution Tools (run locally)

| Tool | Description |
|------|-------------|
| **Computer Use** | Captures mouse and keyboard actions for automating desktop tasks |
| **`apply_patch`** | Same diff-based file editing tool used by Codex CLI |
| **`shell`** | Execute shell commands locally or in hosted containers |

### 9.3 Extensibility

- **Agents as Tools**: Expose an entire agent as a callable tool
- **MCP Servers**: Attach local or remote MCP servers
- **Function Tools**: Custom Python/TypeScript functions as tools
- **Handoffs**: Transfer control between specialized agents

---

## Comparative Analysis

### Tool Coverage Matrix

| Tool Category | Codex CLI | Claude Code | Cursor | Copilot | Devin | Aider | ADK | Windsurf |
|--------------|-----------|-------------|--------|---------|-------|-------|-----|----------|
| File Read | `read_file` | `Read` | Read Files | `read_file` | Editor | Chat context | App-defined | Cascade |
| File Write/Edit | `apply_patch` | `Edit`, `Write` | Edit Files | `apply_edit` | Editor | Edit formats | App-defined | Multi-file |
| Shell/Terminal | `shell`, `exec_command` | `Bash` | Run Shell | `run_terminal` | Terminal | Shell commands | `code_execution` | Terminal |
| Code Search | `glob_file_search`, rg | `Glob`, `Grep` | Semantic + File Search | Codebase Search | Devin Search | Repo Map | App-defined | Codebase index |
| Web Search | `web_search` | `WebSearch` | Web | -- | Browser | Web pages | `google_search` | -- |
| Web Fetch/Browse | -- | `WebFetch` | Browser | -- | Browser | -- | -- | -- |
| Browser Control | -- | -- | Browser | -- | Browser + GUI | -- | -- | Previews |
| Image Input | `view_image` | `Read` (images) | Read Files (images) | -- | GUI interaction | Image input | -- | -- |
| Task Planning | `update_plan` | `TodoWrite` | -- | -- | Interactive Plans | -- | -- | -- |
| Notebook Edit | -- | `NotebookEdit` | -- | -- | -- | -- | -- | -- |
| Sub-agents | Multi-agent | `Task` | Parallel agents | -- | -- | -- | Agent-as-tool | -- |
| Git Integration | Via shell | Via Bash | Via terminal | Native | PR workflow | Native (auto-commit) | -- | Via terminal |
| MCP Support | Yes | Yes | Yes | Yes | -- | -- | Yes | -- |
| Image Generation | -- | -- | Image Gen | -- | -- | -- | -- | -- |

### Safety Model Comparison

| Agent | Sandbox Type | Default Network | Approval Model | Isolation Level |
|-------|-------------|----------------|----------------|-----------------|
| **Codex CLI** | OS-level (Landlock, Seatbelt, Windows Sandbox) | Disabled | Configurable (suggest/auto-edit/full-auto/untrusted) | Strongest local |
| **Claude Code** | Tool-level permissions | Enabled (WebFetch/WebSearch) | Per-tool approval with session persistence | Moderate |
| **Cursor** | IDE sandbox | Enabled | Diff review + terminal approval | IDE-level |
| **Copilot** | IDE trust model | Enabled | Diff review + terminal approval | IDE-level |
| **Devin** | Cloud container isolation | Enabled (browser) | Plan approval + PR review | Strongest overall |
| **Aider** | None (Git safety net) | Enabled | Per-command approval | Weakest |
| **Google ADK** | Application-defined | Application-defined | Application-defined | Framework-dependent |
| **Windsurf** | IDE sandbox | Enabled | Diff review | IDE-level |

### Extensibility Comparison

| Agent | MCP | Custom Tools | Plugin System | Agent-as-Tool |
|-------|-----|-------------|---------------|---------------|
| **Codex CLI** | STDIO + HTTP servers | Via MCP | AGENTS.md config | Multi-agent (experimental) |
| **Claude Code** | Via Skill system | Via MCP | Slash commands | `Task` sub-agents |
| **Cursor** | Yes | Rules system | Extensions | Parallel agents |
| **Copilot** | Yes | VS Code extensions | GitHub Apps | -- |
| **Devin** | -- | Linear, Zapier, Make | Integrations | -- |
| **Aider** | -- | -- | -- | -- |
| **Google ADK** | Native | Function/OpenAPI tools | LangChain/CrewAI/LlamaIndex | Native |
| **Windsurf** | -- | Plugins (VS Code based) | Extensions | -- |

---

## Key Findings

### Consensus: The Core Tool Set

Every major coding agent converges on the same essential tools:
1. **File read** -- Read file contents with path-based access
2. **File write/edit** -- Modify files, with diff/patch formats preferred over full rewrites
3. **Shell execution** -- Run terminal commands with output capture
4. **Code/file search** -- Find files and search content (ripgrep-based or semantic)

These four capabilities form the minimum viable tool set for a coding agent. Any framework building a coding agent should treat these as table stakes.

### Divergence: Specialized Tools

Significant differentiation occurs in:
- **Web search and browsing**: Codex CLI and Claude Code have built-in web search; Cursor and Devin have full browser control
- **Task planning**: Only Codex CLI (`update_plan`) and Claude Code (`TodoWrite`) have dedicated planning tools
- **Sub-agents**: Claude Code's `Task` tool and Cursor's parallel agents represent different approaches to agent composition
- **Notebook editing**: Only Claude Code has a dedicated `NotebookEdit` tool
- **Image generation**: Only Cursor includes built-in image generation

### The apply_patch Pattern

OpenAI has invested heavily in the `apply_patch` tool format, using it across both Codex CLI and the Agents SDK. The model is specifically post-trained to produce this format. This contrasts with Claude Code's `Edit` tool (exact string replacement) and Aider's multiple edit format options. The patch/diff approach is more efficient for large files but requires more precise formatting.

### Safety Architecture Spectrum

From most to least restrictive:
1. **Devin**: Full cloud isolation, PR-based workflow, plan approval
2. **Codex CLI**: OS-level sandbox + configurable approval policy + protected paths
3. **Claude Code**: Tool-level permissions with approval prompts
4. **Cursor/Copilot**: IDE-level sandboxing with diff review
5. **Aider**: No sandbox, relies on Git commits for rollback

### MCP as Universal Extensibility

MCP has become the standard extensibility mechanism, supported by Codex CLI, Claude Code, Cursor, Copilot CLI, Google ADK, and Amazon Q Developer. This means tool ecosystems are increasingly portable across agents.

---

## Practical Implications for Framework Design

1. **Implement the core four tools first**: File read, file write/edit (prefer diff/patch format), shell execution, and code search. These are non-negotiable.

2. **Design the safety model early**: The sandbox architecture is a fundamental design decision. OS-level enforcement (like Codex CLI's approach) provides the strongest guarantees but is platform-specific. Container isolation (like Devin) is simpler but requires cloud infrastructure. Tool-level permissions (like Claude Code) offer a middle ground.

3. **Support MCP from the start**: MCP is the emerging standard for tool extensibility. Building MCP support into the framework enables immediate access to a growing ecosystem of tool servers.

4. **Separate sandbox from approval policy**: Codex CLI's dual-layer model (what the agent *can* do vs. when it must *ask*) is a particularly clean design. These are orthogonal concerns and should be configured independently.

5. **Consider the edit format carefully**: The choice between string replacement (Claude Code's `Edit`), unified diff (`apply_patch`), and full-file rewrite affects model accuracy, token efficiency, and failure modes. Multiple format support (like Aider) provides flexibility but adds complexity.

6. **Plan for web access**: Web search and URL fetching are increasingly expected. Default-off network access with configurable allowlists (as in Codex CLI) balances capability with security.

7. **Task planning tools improve agent performance**: Both Codex CLI and Claude Code include dedicated task planning tools, suggesting these improve agentic workflow quality.

8. **Sub-agent support enables scalability**: The `Task` (Claude Code) and multi-agent (Codex CLI) patterns allow decomposing complex work. This should be a consideration for non-trivial agent frameworks.

---

## Recommendations for Further Research

1. **Benchmark tool reliability**: How often does `apply_patch` vs. `Edit` vs. other edit formats produce correct results across different models?
2. **Sandbox performance overhead**: What is the latency cost of OS-level sandboxing (Landlock, Seatbelt) on agent execution speed?
3. **MCP server ecosystem**: Catalog the available MCP tool servers and assess their maturity and coverage.
4. **Agent-to-agent protocols**: Investigate A2A (Agent-to-Agent) protocol from Google for cross-agent communication.
5. **Edit format training**: Explore whether post-training models on specific edit formats (as OpenAI did with `apply_patch`) meaningfully improves accuracy.

---

## Conclusion

The coding agent tool landscape has matured rapidly, with strong convergence on core capabilities (file I/O, shell, search) and meaningful differentiation in safety models, specialized tools, and extensibility. OpenAI Codex CLI stands out for its sophisticated OS-level sandbox with dual-layer security. Claude Code offers the richest set of built-in tools (15 tools) with strong multi-modal support. Cursor leads in browser-based testing and parallel agent execution. Devin provides the strongest isolation through cloud containers. Google ADK and the OpenAI Agents SDK serve as frameworks rather than agents, offering composable tool primitives for building custom agents.

For a new agent framework, the key takeaway is: start with the four core tools, implement a layered safety model, support MCP for extensibility, and add specialized tools (web search, planning, sub-agents) as the framework matures.

---

## References

### OpenAI Codex CLI
- [Introducing Codex](https://openai.com/index/introducing-codex/) -- OpenAI announcement
- [Codex CLI Documentation](https://developers.openai.com/codex/cli/) -- Official docs
- [Codex CLI Features](https://developers.openai.com/codex/cli/features/) -- Feature documentation
- [Codex CLI Reference](https://developers.openai.com/codex/cli/reference/) -- Command line options
- [Codex Security](https://developers.openai.com/codex/security/) -- Security model documentation
- [Codex Prompting Guide](https://developers.openai.com/cookbook/examples/gpt-5/codex_prompting_guide/) -- Tool usage guide
- [Codex CLI Slash Commands](https://developers.openai.com/codex/cli/slash-commands/) -- Slash command reference
- [Codex GitHub Repository](https://github.com/openai/codex) -- Open source code
- [Codex System Prompt](https://github.com/openai/codex/blob/main/codex-rs/core/prompt.md) -- Agent system prompt
- [Apply Patch API Guide](https://platform.openai.com/docs/guides/tools-apply-patch) -- apply_patch tool documentation

### Claude Code
- [Claude Code Built-in Tools Reference](https://www.vtrivedy.com/posts/claudecode-tools-reference) -- Comprehensive tool inventory
- [Claude Code Tool System Explained](https://callsphere.tech/blog/claude-code-tool-system-explained) -- Tool architecture
- [Claude Code System Prompt](https://gist.github.com/wong2/e0f34aac66caf890a332f7b6f9e2ba8f) -- Tools and system prompt

### Google ADK
- [ADK Documentation](https://google.github.io/adk-docs/) -- Official documentation
- [ADK Built-in Tools](https://google.github.io/adk-docs/tools/built-in-tools/) -- Tool reference
- [ADK Custom Tools](https://google.github.io/adk-docs/tools-custom/) -- Custom tool development
- [ADK Architectural Tour](https://thenewstack.io/what-is-googles-agent-development-kit-an-architectural-tour/) -- Architecture overview
- [ADK GitHub Repository](https://github.com/google/adk-python) -- Open source code
- [Vertex AI Search Tool](https://google.github.io/adk-docs/tools/google-cloud/vertex-ai-search/) -- Search tool docs

### GitHub Copilot
- [Agent Mode 101](https://github.blog/ai-and-ml/github-copilot/agent-mode-101-all-about-github-copilots-powerful-mode/) -- Agent mode overview
- [Introducing Copilot Agent Mode](https://code.visualstudio.com/blogs/2025/02/24/introducing-copilot-agent-mode) -- VS Code integration
- [Copilot CLI GA](https://github.blog/changelog/2026-02-25-github-copilot-cli-is-now-generally-available/) -- CLI general availability
- [Copilot Features](https://docs.github.com/en/copilot/get-started/features) -- Feature documentation

### Cursor
- [Cursor Agent Tools](https://cursor.com/docs/agent/tools) -- Official tool documentation
- [Cursor Agent Overview](https://cursor.com/docs/agent/overview) -- Agent mode overview
- [Cursor Product Page](https://cursor.com/product) -- Product capabilities

### Devin
- [Introducing Devin](https://cognition.ai/blog/introducing-devin) -- Original announcement
- [Devin 2.0](https://cognition.ai/blog/devin-2) -- Major update
- [Devin 2.2 Desktop and Code Review](https://www.digitalapplied.com/blog/devin-2-desktop-code-review-ai-engineer-guide) -- Latest features

### Aider
- [Aider Documentation](https://aider.chat/docs/) -- Official docs
- [Aider GitHub Repository](https://github.com/Aider-AI/aider) -- Open source code

### Windsurf
- [Windsurf Editor](https://windsurf.com/editor) -- Product page
- [Windsurf Review 2026](https://vibecoding.app/blog/windsurf-review) -- Comprehensive review

### OpenAI Agents SDK
- [New Tools for Building Agents](https://openai.com/index/new-tools-for-building-agents/) -- SDK announcement
- [Agents SDK Tools Guide](https://openai.github.io/openai-agents-python/tools/) -- Tool documentation
- [Built-in Tools Guide](https://thenewstack.io/developers-guide-to-the-built-in-tools-of-openai-agents-sdk/) -- Developer guide

### Comparison Sources
- [Best AI Coding Agents 2026](https://www.faros.ai/blog/best-ai-coding-agents-2026) -- Faros AI comparison
- [AI Coding Agent Comparison](https://www.morphllm.com/ai-coding-agent) -- Morph comparison
- [Claude Code vs OpenAI Codex](https://northflank.com/blog/claude-code-vs-openai-codex) -- Head-to-head comparison

---
*This overview synthesizes 30+ sources covering 8 coding agents/frameworks. Research conducted March 2026.*
