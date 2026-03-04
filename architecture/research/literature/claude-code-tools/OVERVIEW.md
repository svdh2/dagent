# Research Overview: Claude Code Built-in Tools

## Research Question
What tools are available in Claude Code (Anthropic's CLI coding agent)? Provide a comprehensive list of all built-in tools it provides to the AI agent, including what each tool does and any permission/safety model around them.

## Executive Summary

Claude Code is Anthropic's agentic CLI coding tool that operates through a set of built-in tools enabling file operations, code execution, search, web access, task management, multi-agent coordination, and IDE integration. Through extensive research of official documentation, system prompt extractions, and community analysis, this overview identifies **approximately 25+ distinct tools** organized into clear functional categories.

The tools operate under a tiered permission system where read-only tools (Read, Glob, Grep, WebSearch) are auto-approved without user interaction, while modification tools (Edit, Write, Bash, NotebookEdit, WebFetch) require explicit user approval. Five permission modes (default, acceptEdits, plan, dontAsk, bypassPermissions) provide graduated control over automation levels. The system also supports declarative allow/deny/ask rules evaluated in priority order (deny first, then ask, then allow), with organizational managed settings for enterprise deployment.

The tool set has evolved over time, with newer additions like LSP (Language Server Protocol) integration, multi-agent coordination tools (Task, SendMessageTool, TeammateTool), and worktree management (EnterWorktree) reflecting the platform's maturation from a simple CLI assistant into a full-featured agentic development environment.

## Methodology
- **Sources Analyzed**: 10+ sources including official Anthropic documentation, GitHub repositories, extracted system prompts, and technical blog posts
- **Source Type**: Reputable web sources (official docs, GitHub, technical blogs)
- **Publication Range**: 2025 - 2026
- **Source Breakdown**: Official Anthropic documentation (4), GitHub system prompt extractions (3), Technical blog posts and references (4)
- **Access Notes**: All primary sources were publicly accessible. System prompt details were obtained from community-maintained repositories that extract and publish Claude Code's tool descriptions.

---

## Complete Tool Inventory

### Category 1: File Operations

#### Read (ReadFile)
**Purpose**: Read file contents from the local filesystem with multimodal support.

**Parameters**:
- `file_path` (required): Absolute path to the file
- `offset` (optional): Line number to start reading from
- `limit` (optional): Number of lines to read

**Key Details**:
- Default: reads up to 2000 lines from file start; lines longer than 2000 characters are truncated
- Output format: `cat -n` style with 1-indexed line numbers
- Supports text files, images (PNG, JPG), PDFs (page-by-page, max 20 pages per request), and Jupyter notebooks (.ipynb)
- Cannot read directories (use `ls` via Bash instead)
- Empty files trigger a system warning

**Permission Level**: **Read-only -- auto-approved** (no user approval needed)

---

#### Write
**Purpose**: Create new files or completely overwrite existing files.

**Parameters**:
- `file_path` (required): Absolute path
- `content` (required): Complete file content to write

**Key Details**:
- Enforces a **read-before-write validation**: existing files must be read in the current session before writing
- Atomic operation (all-or-nothing)
- The Edit tool is preferred for modifications to existing files; Write is for new files or complete rewrites
- Will not create documentation/README files unless explicitly requested

**Permission Level**: **Modification -- requires user approval** (auto-approved in acceptEdits mode)

---

#### Edit
**Purpose**: Perform exact string replacements in files.

**Parameters**:
- `file_path` (required): Absolute path
- `old_string` (required): Exact text to find (must be unique in file unless `replace_all` is true)
- `new_string` (required): Replacement text (must differ from old_string)
- `replace_all` (optional, default false): Replace all occurrences

**Key Details**:
- Uses exact string matching, not regex
- Fails if `old_string` is not unique (unless `replace_all` is set)
- Whitespace and indentation are preserved exactly as in source
- Requires prior Read in current session
- Edit permission rules apply to all built-in tools that edit files

**Permission Level**: **Modification -- requires user approval** (auto-approved in acceptEdits mode)

---

#### MultiEdit
**Purpose**: Make multiple find-and-replace operations in a single file atomically.

**Key Details**:
- Allows batching multiple Edit-like operations in one tool call
- Atomic: all edits succeed or none are applied
- Useful for making several related changes to one file efficiently

**Permission Level**: **Modification -- requires user approval**

---

#### NotebookEdit
**Purpose**: Edit Jupyter notebook (.ipynb) cells.

**Parameters**:
- `notebook_path` (required): Absolute path to the notebook
- `new_source` (required): New cell content
- `cell_id` (optional): ID of cell to edit; for insert mode, new cell is inserted after this cell
- `cell_type` (optional): "code" or "markdown" (required for insert mode)
- `edit_mode` (optional): "replace" (default), "insert", or "delete"

**Key Details**:
- Cells are 0-indexed
- Supports replacing, inserting, and deleting cells

**Permission Level**: **Modification -- requires user approval**

---

### Category 2: Search and Discovery

#### Glob
**Purpose**: Fast file pattern matching across the codebase by filename.

**Parameters**:
- `pattern` (required): Glob pattern (e.g., `**/*.js`, `src/**/*.ts`)
- `path` (optional): Directory to search in; defaults to current working directory

**Key Details**:
- Returns matching file paths sorted by modification time (most recent first)
- Supports patterns: `*`, `**`, `?`, `{a,b}`, `[abc]`, `[a-z]`
- Optimized for large codebases

**Permission Level**: **Read-only -- auto-approved**

---

#### Grep
**Purpose**: High-performance content search across files using ripgrep.

**Parameters**:
- `pattern` (required): Regular expression pattern
- `path` (optional): File or directory to search
- `glob` (optional): Glob pattern to filter files (e.g., `*.js`)
- `type` (optional): File type filter (e.g., `js`, `py`, `rust`)
- `output_mode` (optional): `files_with_matches` (default), `content`, or `count`
- `-i` (optional): Case-insensitive search
- `-n` (optional): Show line numbers (default true with content mode)
- `-A`, `-B`, `-C` (optional): Lines after, before, or around matches (content mode only)
- `multiline` (optional): Enable cross-line pattern matching
- `head_limit` (optional): Limit output to first N results

**Key Details**:
- Built on ripgrep binary for performance
- Literal braces need escaping (e.g., `interface\{\}` to find `interface{}`)
- Single-line matching by default; use `multiline: true` for patterns spanning lines

**Permission Level**: **Read-only -- auto-approved**

---

### Category 3: Command Execution

#### Bash
**Purpose**: Execute shell commands in a persistent terminal session.

**Parameters**:
- `command` (required): Shell command to execute
- `description` (optional): 5-10 word description of what the command does
- `timeout` (optional): Milliseconds, default 120000 (2 min), max 600000 (10 min)
- `run_in_background` (optional): Execute asynchronously

**Key Details**:
- Working directory persists between calls but shell state does not
- Output truncated at approximately 30,000 characters
- Agents are instructed to avoid using Bash for operations that have dedicated tools (e.g., avoid `grep`, `cat`, `find` when Grep, Read, Glob exist)
- Supports command chaining: `&&` for sequential dependent commands, `;` for sequential independent, or multiple parallel Bash calls
- Never uses interactive flags (`-i`) as they require input not supported in the agent loop

**Safety Restrictions**:
- Never updates git config
- Never skips hooks (`--no-verify`) or bypasses signing unless user explicitly asks
- Never force-pushes to main/master
- Prefers creating new commits over amending
- Blocks risky web-fetching commands (`curl`, `wget`) by default in the command blocklist
- Suspicious commands require manual approval even if previously allowlisted (command injection detection)

**Permission Level**: **Requires user approval** (with per-command "don't ask again" that persists per project directory)

---

#### BashOutput
**Purpose**: Retrieve incremental output from background shell processes.

**Parameters**:
- `bash_id` (required): Background shell identifier
- `filter` (optional): Regex to filter output lines

**Key Details**:
- Returns only new output since last check (non-blocking)
- Filter permanently removes non-matching lines from output

**Permission Level**: Auxiliary to Bash

---

#### KillShell
**Purpose**: Terminate background bash shell processes.

**Parameters**:
- `shell_id` (required): Shell identifier to terminate

---

### Category 4: Web Operations

#### WebSearch
**Purpose**: Search the web for current information and return links.

**Parameters**:
- `query` (required): Search query (min 2 characters)
- `allowed_domains` (optional): Only include results from these domains
- `blocked_domains` (optional): Exclude results from these domains

**Key Details**:
- Returns minimal results: only `title` and `url` from search results
- Discards `page_age` and `encrypted_content` fields
- Agent must use WebFetch separately to retrieve actual page content
- Only available in the US
- Not available on Bedrock/Vertex (first-party Anthropic API only)
- Must include sources in response with markdown hyperlinks

**Permission Level**: **Read-only -- auto-approved**

---

#### WebFetch
**Purpose**: Fetch content from a URL and process it with an AI model.

**Parameters**:
- `url` (required): Fully-formed valid URL (max 2000 characters)
- `prompt` (required): The question/instruction to apply to the fetched content

**Key Details**:
- Converts HTML to Markdown using Turndown library; truncates to approximately 100 KB
- Passes content to Claude 3.5 Haiku (a smaller, faster model) for processing
- Returns concise answer only, never raw HTML/Markdown
- Enforces strict 125-character maximum for quotes
- 15-minute self-cleaning cache for repeated URL access
- HTTP automatically upgraded to HTTPS
- URL credentials are stripped for security
- Domain deny-list checked via `domain_info` API endpoint
- Redirect handling: informs of cross-host redirects, requiring a new request
- Uses a **separate context window** to avoid injecting potentially malicious prompts (prompt injection defense)

**Permission Level**: **Requires user approval** (network request)

---

### Category 5: Planning and Task Management

#### TodoWrite
**Purpose**: Create and manage structured task lists for the current coding session.

**Parameters**:
- `todos` (required): Array of todo items, each with:
  - `content` (required): Imperative form describing the task (e.g., "Run tests")
  - `activeForm` (required): Present continuous form (e.g., "Running tests")
  - `status` (required): `pending`, `in_progress`, or `completed`

**Key Details**:
- Used for complex multi-step tasks (3+ steps)
- Exactly ONE task must be `in_progress` at any time
- Tasks should be marked complete immediately after finishing
- Tasks should only be marked completed when fully accomplished (not partial)
- No-longer-relevant tasks should be removed entirely

**Permission Level**: Auto-approved (planning/tracking tool)

---

#### TodoRead
**Purpose**: Read the current task list state.

**Permission Level**: Auto-approved

---

#### ExitPlanMode (exit_plan_mode)
**Purpose**: Exit planning mode after presenting an implementation strategy to the user.

**Parameters**:
- `plan` (required): The implementation plan in markdown format

**Key Details**:
- Only used for code implementation tasks, not research/exploration
- Ambiguities should be clarified with AskUserQuestion before exiting
- Plan should be concise

---

#### EnterPlanMode
**Purpose**: Enter planning mode for exploring implementation approaches before making changes.

**Key Details**:
- In plan mode, Claude can analyze code and create plans but cannot make changes
- 878 tokens in system prompt description

---

### Category 6: Agent and Sub-Agent Management

#### Task
**Purpose**: Launch autonomous sub-agents for complex, multi-step work.

**Parameters**:
- `prompt` (required): Detailed task description
- `description` (required): 3-5 word summary
- `subagent_type` (required): Type of agent to launch

**Available Sub-Agent Types**:
1. **general-purpose**: Full-featured agent for research, code search, multi-step tasks (has access to all tools)
2. **Explore**: Codebase exploration agent with configurable thoroughness levels: quick, medium, "very thorough" (limited to Glob, Grep, Read, Bash)
3. **statusline-setup**: Configure status line display (limited to Read, Edit)
4. **output-style-setup**: Create output style configuration (limited to Read, Write, Edit, Glob, Grep)

**Key Details**:
- Sub-agents are stateless; they return a single final report
- Multiple agents can be launched concurrently in one message
- Results are not visible to the user until the main agent references them
- Not recommended for specific file reads or single class definition lookups

**Permission Level**: Controlled via `Agent(AgentName)` permission rules

---

#### Skill
**Purpose**: Execute user-defined skills (slash commands) within the main conversation.

**Parameters**:
- `skill` (required): Skill name (e.g., "commit", "review-pr", "pdf")
- `args` (optional): Arguments for the skill

**Key Details**:
- Only invoke skills from the available list
- Do not invoke a skill that is already running
- Not for built-in CLI commands like `/help` or `/clear`

---

#### SlashCommand
**Purpose**: Execute custom slash commands defined in user configuration.

**Parameters**:
- `command` (required): Slash command with arguments

**Key Details**:
- Commands defined in `.claude/commands/*.md`
- Execute sequentially if multiple are requested
- Only use commands present in the Available Commands list

---

### Category 7: User Interaction

#### AskUserQuestion
**Purpose**: Ask the user questions with structured multiple-choice options.

**Parameters**:
- `questions` (required): Array of 1-4 Question objects, each containing:
  - `question`: Complete question text
  - `header`: Short label (max 12 characters)
  - `multiSelect` (optional): Allow multiple selections
  - `options`: Array of 2-4 options, each with `label` and `description`

**Key Details**:
- 1-4 questions per call, 2-4 options per question
- An "Other" option is automatically added to all questions
- Users can always provide custom free-text input
- Used during Plan mode for requirement clarification

---

### Category 8: Multi-Agent / Swarm Coordination

#### SendMessageTool
**Purpose**: Enable agent teammates to send messages and handle protocol requests/responses within a team (swarm) environment.

**Message Types**:
1. **"message"**: Direct message to a specific teammate (requires `recipient`, `content`, `summary`)
2. **"broadcast"**: Team-wide message to all teammates (requires `content`, `summary`). Warning: scales linearly with team size
3. **"shutdown_request"**: Request a teammate to gracefully shut down
4. **"shutdown_response"**: Approve or reject a shutdown request
5. **"plan_approval_response"**: Review and approve/reject teammate plans

**Key Details**:
- Plain text output is not visible to teammates; must use this tool to communicate
- Always reference teammates by name, never UUID
- Teammate messages auto-deliver; no manual inbox checking needed

---

#### TeammateTool
**Purpose**: Manage teams and coordinate swarm members.

**Key Details**:
- 1642 tokens in system prompt (the largest tool description)
- Used for multi-agent orchestration scenarios

---

### Category 9: Git and Version Control

#### EnterWorktree
**Purpose**: Create an isolated git worktree and switch the current session into it.

**Parameters**:
- `name` (optional): Name for the worktree (random name generated if not provided)

**Key Details**:
- Creates a new git worktree inside `.claude/worktrees/` with a new branch based on HEAD
- Only used when the user explicitly says "worktree"
- On session exit, the user is prompted to keep or remove the worktree
- Must be in a git repository (or have WorktreeCreate/WorktreeRemove hooks configured)
- Must not already be in a worktree

---

### Category 10: IDE Integration

#### getDiagnostics
**Purpose**: Get language diagnostics from VS Code's language server.

**Parameters**:
- `uri` (optional): File URI; if omitted, returns all diagnostics

**Key Details**:
- Queries VS Code language server for errors, warnings, and informational messages
- Only available when running in VS Code IDE context

---

#### executeCode
**Purpose**: Execute Python code in a Jupyter kernel within VS Code.

**Parameters**:
- `code` (required): Python code to execute

**Key Details**:
- Executes in the current Jupyter kernel
- State persists across calls (variables, imports remain)
- Only available when running in VS Code with a Jupyter kernel active

---

#### LSP (Language Server Protocol)
**Purpose**: Provide real-time code intelligence by integrating with language servers.

**Key Details**:
- Provides diagnostics, go-to-definition, find-references, type information, and documentation
- Available as a plugin/integration rather than a core tool
- 255 tokens in system prompt description

---

### Category 11: MCP (Model Context Protocol) Resources

#### ListMcpResourcesTool
**Purpose**: List available resources from configured MCP servers.

**Parameters**:
- `server` (optional): Filter by server name

---

#### ReadMcpResourceTool
**Purpose**: Read a specific resource from an MCP server.

**Parameters**:
- `server` (required): MCP server name
- `uri` (required): Resource URI

---

### Category 12: Utility / System

#### Sleep
**Purpose**: Wait/pause with early wake on user input.

**Key Details**:
- 154 tokens in system prompt description
- Used sparingly; agents are instructed to avoid unnecessary sleep commands

---

#### Computer
**Purpose**: Chrome browser computer automation tool.

**Key Details**:
- 161 tokens in system prompt description
- Used for browser-based interactions when needed
- Likely limited to specific deployment contexts

---

## Permission and Safety Model

### Three-Tier Permission System

| Tool Type | Examples | Approval Required | "Don't Ask Again" Behavior |
|:----------|:---------|:------------------|:--------------------------|
| Read-only | File reads, Grep, Glob, WebSearch | No | N/A (always auto-approved) |
| Bash commands | Shell execution | Yes | Permanently per project directory and command |
| File modification | Edit, Write, NotebookEdit | Yes | Until session end only |

### Five Permission Modes

| Mode | Description | Behavior |
|:-----|:------------|:---------|
| `default` | Standard behavior | Prompts on first use of each tool requiring approval |
| `acceptEdits` | Auto-accept file edits | File edits and filesystem operations (`mkdir`, `rm`, `mv`, `cp`, `touch`) are auto-approved; Bash still requires approval |
| `plan` | Planning mode | No tool execution; Claude analyzes and plans only |
| `dontAsk` | Strict pre-approval | Auto-denies tools unless pre-approved via `/permissions` or `permissions.allow` rules |
| `bypassPermissions` | Skip all checks | All tools run without prompts. Only for isolated environments. Can be disabled by administrators. |

### Permission Rule Evaluation Order

When Claude requests a tool, the SDK checks permissions in this exact order:
1. **Hooks**: PreToolUse hooks run first and can allow, deny, or pass through
2. **Permission rules**: Checked in order: deny (block always) -> ask (prompt) -> allow (permit)
3. **Permission mode**: Apply the active mode's defaults
4. **canUseTool callback**: If still unresolved, call the runtime callback

### Declarative Permission Rules

Rules follow the format `Tool` or `Tool(specifier)`:
- `Bash(npm run build)` -- matches the exact command
- `Bash(npm *)` -- wildcard matching for commands starting with "npm "
- `Read(./.env)` -- matches reading a specific file
- `Edit(/src/**/*.ts)` -- gitignore-style path patterns
- `WebFetch(domain:example.com)` -- domain-based filtering
- `mcp__puppeteer__puppeteer_navigate` -- MCP tool-level control
- `Agent(Explore)` -- sub-agent control

### Built-in Security Protections

1. **Sandboxed Bash**: Filesystem and network isolation via `/sandbox`, reducing permission prompts by 84% in internal usage
2. **Write access restriction**: Can only write to the folder where Claude Code was started and its subfolders
3. **Command blocklist**: Blocks risky commands (`curl`, `wget`) by default
4. **Command injection detection**: Suspicious commands require manual approval even if previously allowlisted
5. **Isolated context windows**: WebFetch uses a separate context window to prevent prompt injection
6. **Trust verification**: First-time codebase runs and new MCP servers require trust verification
7. **Fail-closed matching**: Unmatched commands default to requiring manual approval
8. **Prompt fatigue mitigation**: Support for allowlisting frequently used safe commands
9. **Natural language descriptions**: Complex bash commands include human-readable explanations

### Managed Settings for Organizations

Administrators can deploy managed settings that cannot be overridden:
- `disableBypassPermissionsMode`: Prevent unrestricted mode
- `allowManagedPermissionRulesOnly`: Only admin-defined rules apply
- `allowManagedHooksOnly`: Only managed hooks load
- `allowManagedMcpServersOnly`: Only admin-approved MCP servers
- `sandbox.network.allowManagedDomainsOnly`: Admin-controlled network access

---

## Tool Availability by Context

| Tool | CLI (Terminal) | VS Code IDE | Cloud/Web | Sub-Agents |
|:-----|:--------------|:------------|:----------|:-----------|
| Read, Write, Edit | Yes | Yes | Yes | Varies by agent type |
| Bash | Yes | Yes | Yes (sandboxed VM) | general-purpose, Explore |
| Glob, Grep | Yes | Yes | Yes | Most agents |
| WebFetch, WebSearch | Yes | Yes | Yes | general-purpose |
| getDiagnostics | No | Yes | No | No |
| executeCode | No | Yes (Jupyter) | No | No |
| NotebookEdit | Yes | Yes | Yes | general-purpose |
| TodoWrite/TodoRead | Yes | Yes | Yes | No (main agent only) |
| Task (sub-agents) | Yes | Yes | Yes | No (main agent only) |
| SendMessageTool | Swarm mode | Swarm mode | Swarm mode | Yes |
| EnterWorktree | Yes | Limited | No | No |
| LSP | Plugin | Plugin | Plugin | No |

---

## Evolution and Timeline

- **Early 2025**: Core tools established (Read, Write, Edit, Bash, Glob, Grep)
- **Mid 2025**: Web tools added (WebFetch, WebSearch); TodoWrite for task tracking
- **Late 2025**: Sub-agent system (Task tool) with Explore agent; LSP integration; SendMessageTool for multi-agent swarms; EnterWorktree for git worktree management
- **Early 2026**: MultiEdit for atomic multi-operation edits; refined permission modes; managed settings for enterprise; sandbox improvements; Computer tool for browser automation

---

## Practical Implications

1. **For agent developers building on Claude Code**: The tool set provides a complete development environment. The separation between read-only (auto-approved) and modification (approval-required) tools creates a natural safety boundary that can be relaxed via permission modes as trust is established.

2. **For enterprise deployment**: Managed settings provide centralized control over permissions, hooks, MCP servers, and network access. The `dontAsk` mode with explicit allow rules is recommended for CI/CD pipelines.

3. **For designing similar agent systems**: Claude Code's architecture demonstrates best practices: dedicated tools for common operations (avoiding shell for file operations), tiered permissions, isolated context windows for web content, and sub-agent delegation for complex tasks.

4. **Security considerations**: The defense-in-depth approach (permission rules + sandboxing + command blocklist + injection detection + isolated contexts) provides multiple layers of protection. However, `bypassPermissions` mode should only be used in fully isolated environments.

---

## References

- [Claude Code GitHub Repository](https://github.com/anthropics/claude-code) - Official source code and documentation
- [Claude Code Security Documentation](https://code.claude.com/docs/en/security) - Official security and safety model
- [Claude Code Permissions Documentation](https://code.claude.com/docs/en/permissions) - Official permission system reference
- [Claude Agent SDK Permissions](https://platform.claude.com/docs/en/agent-sdk/permissions) - SDK permission modes and configuration
- [Claude Code Built-in Tools Reference (vtrivedy)](https://www.vtrivedy.com/posts/claudecode-tools-reference) - Comprehensive community tool reference
- [Claude Code System Prompts (Piebald-AI)](https://github.com/Piebald-AI/claude-code-system-prompts) - Extracted system prompts with all 18 tool descriptions
- [Claude Code Tools and System Prompt (wong2)](https://gist.github.com/wong2/e0f34aac66caf890a332f7b6f9e2ba8f) - System prompt extraction with tool details
- [Claude Code Internal Tools Implementation (bgauryy)](https://gist.github.com/bgauryy/0cdb9aa337d01ae5bd0c803943aa36bd) - Detailed internal tool implementation analysis
- [Inside Claude Code's Web Tools (Mikhail Shilkov)](https://mikhail.io/2025/10/claude-code-web-tools/) - Deep dive into WebFetch and WebSearch internals
- [Claude Code Sandboxing Engineering Blog](https://www.anthropic.com/engineering/claude-code-sandboxing) - Official engineering post on sandboxing architecture

---
*This overview synthesizes 10+ sources covering official Anthropic documentation, community-maintained system prompt extractions, and technical analysis posts. Individual source details are referenced inline throughout the document.*
