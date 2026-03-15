AGENTS — Repository Agent Guidelines
===================================

Purpose
-------
- Provide concise, actionable rules for agentic coding tools (and humans) to
  build, run, lint, test, and safely edit this repository.

Quick setup (virtualenv + deps)
-------------------------------
- Create & activate a venv (macOS / Linux):

  ```bash
  python -m venv venv
  source venv/bin/activate
  ```

- Windows (PowerShell):

  ```powershell
  python -m venv venv
  venv\Scripts\Activate.ps1
  ```

- Install runtime / dev dependencies: if a `requirements.txt` exists prefer
  `pip install -r requirements.txt`. Otherwise install the common tools:

  ```bash
  pip install anthropic mcp httpx python-dotenv
  pip install black ruff isort pytest pytest-asyncio pytest-cov httpx[http2]
  ```

Run / Develop
-------------
- Run the main interactive agent:

  ```bash
  source venv/bin/activate
  python agent.py
  ```

- Run the MCP server for local tool testing:

  ```bash
  python weather_server.py
  ```

- Prefer `python -m <module>` when you add CLI entrypoints or packaging.

Build, Lint & Format
--------------------
- Recommended toolset: `black`, `ruff`, `isort`.
- Typical pre-commit workflow:

  ```bash
  isort .        # sort and group imports
  black .        # format code
  ruff check .   # lint and surface issues
  ```

- Fix lint errors automatically when possible: `ruff --fix .` before commit.

Testing
-------
- This project currently ships no tests by default. Add tests under `tests/`.
- Install testing tools: `pytest`, `pytest-asyncio`, `httpx[http2]`.

- Run all tests:

  ```bash
  pytest -q
  ```

- Run a single test file (fast feedback):

  ```bash
  pytest tests/test_module.py -q
  ```

- Run a single test function (targeted):

  ```bash
  pytest tests/test_module.py::test_function_name -q
  ```

- Run tests that match a keyword (useful for partial names):

  ```bash
  pytest -k "partial_name" -q
  ```

- Run a single async test (explicit example):

  ```bash
  pytest tests/test_weather.py::test_get_coordinates -q
  ```

- Coverage (optional):

  ```bash
  pip install pytest-cov
  pytest --cov=./ -q
  ```

Repository conventions & code style
---------------------------------
- Language: Python 3.10+.
- Formatting: follow `black` defaults (line length 88). Use `isort` for imports.
- Type hints: prefer explicit typing for public functions and module-level
  callables. Keep annotations readable and avoid over-engineering for trivial
  internal helpers.

Imports
- Order imports and separate groups with a single blank line in this order:
  1. Standard library (os, sys, json, asyncio, typing)
  2. Third-party libraries (httpx, anthropic, mcp, pydantic, etc.)
  3. Local application modules
- Use `isort` to enforce ordering. Avoid `from module import *`.

Naming
- Modules / files: `lowercase_with_underscores.py`.
- Functions and variables: `snake_case`.
- Classes: `PascalCase`.
- Constants: `ALL_CAPS_WITH_UNDERSCORES`.
- Private/internal: single leading underscore (e.g. `_helper`).

Docstrings & comments
- Use triple-quoted docstrings for modules, classes, and public functions.
- For non-trivial public functions include `Args` and `Returns` sections.
- Prefer clear code; use comments to explain why something is implemented a
  particular way, not what the code does.

Async / concurrency
- Use `async def` + `await` for IO-bound operations.
- Prefer `httpx.AsyncClient()` with `async with` to ensure connections close:

  ```py
  async with httpx.AsyncClient() as client:
      resp = await client.get(url)
  ```

- Never block the event loop with long-running CPU work; offload to threads
  or processes when necessary.

Types & return values
- Prefer concrete return types for public functions (e.g. `-> tuple[float, float, str]`).
- Use `dataclasses` or `pydantic` models for structured, validated data.

Error handling
--------------
- Raise specific exceptions (`ValueError`, `TypeError`, or custom exceptions)
  for invalid inputs and contract violations.
- Avoid broad `except Exception:` in libraries; it should only be used at
  top-level entrypoints where errors are logged and a process exit is
  appropriate.
- When catching broad exceptions, always log the exception with stack trace.

Logging
-------
- Use Python's `logging` module for library-level logs.
- Configure logging handlers in entrypoints only (e.g. `agent.py` or
  `weather_server.py`), not inside library modules.

MCP / Anthropic-specific rules
-----------------------------
- When implementing MCP server tools follow these conventions:
  - `@server.list_tools()` should return `list[Tool]` (Tool definitions).
  - `@server.call_tool(name: str, arguments: dict)` should return
    `list[TextContent]` (wrap responses as `TextContent(type="text", text=...)`).
- Tool input schemas should be JSON Schema dicts and mark required fields.
- For Anthropic client usage, send `client.messages.create(...)` with
  `system`, `tools`, and `messages` and wire tool results via `tool_result`
  blocks to original `tool_use` ids.

Prompting & system prompt rules
------------------------------
- Respect formatting constraints enforced by system prompts (for example:
  "no Markdown"). Do not override such constraints in agent code.
- Store system prompts in constants (e.g. `SYSTEM_PROMPT`) and document the
  expectations (required response format) close to where they are used.

Files & security
---------------
- Never commit secrets (API keys, credentials). Use `.env` + `python-dotenv`
  or a secret manager. `.env` is already listed in `.gitignore` for this repo.
- If adding credential files, document them in `README.md` and ensure they
  are ignored by git.

Cursor / Copilot rules
----------------------
- No `.cursor/rules/` or `.cursorrules` files were found in this repository.
- No `.github/copilot-instructions.md` was found. If you add Copilot
  configuration, place it under `.github/` and mirror rules here.

Git & workspace hygiene for agents
---------------------------------
- NEVER run destructive git commands (`git reset --hard`, `git checkout --`)
  unless explicitly authorized by a human.
- Agents should not create commits unless explicitly asked. When asked to
  commit, keep commits small, include a clear message, and avoid adding
  secrets.

Where to look
-------------
- Main executable agent: `agent.py`
- MCP server + tools: `weather_server.py`
- Environment variables: `.env` (not committed)

If blocked
----------
- If a required secret or value is missing, add a single targeted question in
  the repository's issue tracker or ask maintainers and propose a reasonable
  default for short-term testing. Record the decision in this file.

Maintenance
-----------
- Keep this file up to date as the project evolves. Agents may rely on it
  for automated behavior, so make changes intentionally and conservatively.

----
Generated/maintained for agentic tools. Update when project conventions or
tooling change.
