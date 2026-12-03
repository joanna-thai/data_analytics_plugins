# Installation & connecting each agent tool

The repository is **simultaneously** a Claude Code plugin + marketplace, an
[Agent Plugins 1.0](https://agent-plugins.org/specification) plugin (Codex, Copilot CLI,
VS Code, Cursor), a Cursor plugin and a Gemini CLI extension. All of them share the same
`skills/` folder. For agents without a plugin system, `tools/install.py` copies or links
the files into the locations that agent reads.

If you fork this repo, replace `joanna-thai` with your account or org.

## Compatibility matrix

| Component | Claude Code | Codex | Copilot CLI | VS Code Copilot | Cursor | Gemini CLI |
|---|---|---|---|---|---|---|
| Skills (21) | ✅ plugin | ✅ plugin | ✅ plugin | ✅ plugin / `.github/skills` | ✅ plugin | ✅ extension `skills/` |
| Commands (18) | ✅ `/data-analytics:<cmd>` | ✅ as explicit skills `$<cmd>` via installer | use skills | ✅ prompt files via installer | ✅ plugin commands | ✅ `/<cmd>` (TOML) |
| Agents (10) | ✅ plugin | ✅ `.codex/agents/*.toml` via installer | ✅ plugin (`com.github.copilot/agents`) | ✅ `.github/agents` via installer | ✅ plugin | preview (`agents/`) |
| Hooks (5) | ✅ plugin | ✅ plugin `hooks/hooks.json`* | — | — | — | — |
| Always-on rules | snippet → `CLAUDE.md` | `AGENTS.md` | `AGENTS.md` | `.github/instructions` | `rules/*.mdc` | `GEMINI.md` |
| MCP snippets | `mcp/claude.mcp.json` | `mcp/codex.config.toml` | `~/.copilot/mcp-config.json` | `mcp/vscode.mcp.json` | `.cursor/mcp.json` | `.gemini/settings.json` |

\* Codex exposes `CLAUDE_PLUGIN_ROOT` to plugin hooks for compatibility. Tool names can differ
between agents, so check the guard hooks fire with a harmless test (below) after installing.

---

## Claude Code

```text
/plugin marketplace add joanna-thai/data_analytics_plugins
/plugin install data-analytics@data-analytics-plugins
```

Or from a shell: `claude plugin marketplace add joanna-thai/data_analytics_plugins && claude plugin install data-analytics@data-analytics-plugins`.

- Commands are namespaced: `/data-analytics:da-setup`. The short form `/da-setup` also works
  when no other command has that name.
- Agents appear in `/agents`. Claude delegates to them automatically, or you can ask:
  "use the statistician agent".
- Local development: `claude --plugin-dir /path/to/data_analytics_plugins`. Validate with
  `claude plugin validate .`.
- **Team rollout:** add the marketplace to the project's `.claude/settings.json` so teammates
  are prompted to install it:
  ```json
  {
    "extraKnownMarketplaces": {
      "data-analytics-plugins": { "source": { "source": "github", "repo": "joanna-thai/data_analytics_plugins" } }
    },
    "enabledPlugins": { "data-analytics@data-analytics-plugins": true }
  }
  ```

## OpenAI Codex (CLI / IDE / app)

```bash
codex plugin marketplace add joanna-thai/data_analytics_plugins
codex plugin add data-analytics@data-analytics-plugins     # or pick it in /plugins
```

Codex reads the root `plugin.json` (Agent Plugins format, with an `extensions.com.openai`
block) and the shared `skills/`. Invoke a skill explicitly with `$sql-analysis`, or let Codex
pick one from its description.

For the commands-as-skills, custom agents and the always-on `AGENTS.md` block, also run:

```bash
python3 tools/install.py --agent codex --target /path/to/your/project   # or --scope user
```

This writes:
- `.agents/skills/`: the 21 skills plus 18 explicit workflow skills (`$investigate-metric`, …)
- `.codex/agents/*.toml`: the 10 specialists
- `.codex/hooks.json`: hook scripts with absolute paths
- the working agreement into `AGENTS.md`

MCP: append from [`mcp/codex.config.toml`](../mcp/codex.config.toml) to `~/.codex/config.toml`,
or run `codex mcp add duckdb -- uvx mcp-server-motherduck --db-path ./data/analytics.duckdb`.

## GitHub Copilot

**Copilot CLI**

```bash
copilot plugin install joanna-thai/data_analytics_plugins
# or via the marketplace: copilot plugin marketplace add joanna-thai/data_analytics_plugins
```

This loads the skills, plus the agents from `com.github.copilot/agents/*.agent.md`.

**VS Code (Copilot Chat agent mode) and the Copilot cloud agent.** Either add this repo
under the `chat.plugins.marketplaces` setting, or vendor the files into your repository so
the whole team (and the cloud agent) gets them:

```bash
python3 tools/install.py --agent copilot --target /path/to/your/repo
```

This writes:
- `.github/skills/`: 21 skills
- `.github/agents/*.agent.md`: 10 custom agents, picked from the agents dropdown
- `.github/prompts/*.prompt.md`: 18 prompt files, run as `/write-query …`
- `.github/instructions/data-analytics.instructions.md`: the always-on working agreement

MCP: copy [`mcp/vscode.mcp.json`](../mcp/vscode.mcp.json) to `.vscode/mcp.json`. It prompts
for secrets through `inputs`, so none are stored in the file.

## Cursor

Install from the Cursor marketplace once published (the manifest is `.cursor-plugin/plugin.json`).
It loads skills, agents, commands and the generated rule `dist/cursor/rules/data-analytics.mdc`.

Or vendor it into a repo:

```bash
python3 tools/install.py --agent cursor --target /path/to/your/repo
```

This writes `.cursor/rules/data-analytics.mdc` (always applied), `.cursor/commands/*.md`,
`.cursor/skills/`, and the `AGENTS.md` block.

MCP: use the `mcpServers` object from [`mcp/claude.mcp.json`](../mcp/claude.mcp.json) in `.cursor/mcp.json`.

## Gemini CLI (and Antigravity CLI)

```bash
gemini extensions install https://github.com/joanna-thai/data_analytics_plugins
```

This loads `GEMINI.md` (the working agreement), `commands/*.toml` (`/da-setup`,
`/investigate-metric` …) and `skills/`. Antigravity CLI users can convert it with
`agy plugin import gemini`. Workspace skills then live in `.agents/skills/`.

Vendoring alternative: `python3 tools/install.py --agent gemini --target /path/to/repo`.

## Any other agent

Most agents now read `AGENTS.md` and `.agents/skills/<name>/SKILL.md`. Run
`python3 tools/install.py --agent codex --target <repo>`. It produces exactly those files, plus
explicit workflow skills that any skills-aware agent can run.

---

## Installer reference

```text
python3 tools/install.py --agent {claude,codex,copilot,cursor,gemini,all}
                         [--scope project|user] [--target DIR] [--dry-run] [--force] [--link]
```

- It never overwrites existing files unless you pass `--force`. It lists what it skipped.
- `--link` creates symlinks back to this repo, so `git pull` here updates every project.
- Running it again updates the `<!-- data-analytics:start/end -->` block in
  `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` and leaves the rest of the file alone.
- For Claude Code it prints the hooks JSON instead of editing your `settings.json`.

## Verify the installation

1. Ask: *"Which data-analytics skills do you have?"* The agent should list them.
2. Run `/da-setup` (or `$da-setup`) in a data repo. You should get a `DATA_CONTEXT.md`.
3. Hook check (Claude Code / Codex): ask the agent to run
   `echo "DROP TABLE demo"`. The guard should ask for confirmation.
4. `/da-doctor` reports Python libraries, the connection and MCP status.

## Python requirements

The hook scripts and helper scripts need **Python ≥ 3.9 and only the standard library**.
Optional libraries add capabilities:
- `pandas` / `duckdb` / `pyarrow`: Parquet and Excel profiling
- `scipy`: exact t-distribution
- `matplotlib`: charts
- `xlsxwriter` or `openpyxl`: Excel reports
- `sqlglot`: SQL parsing and transpiling
- `sqlfluff`: linting
- the warehouse connectors: connection tests

```bash
pip install -r requirements-optional.txt
```
