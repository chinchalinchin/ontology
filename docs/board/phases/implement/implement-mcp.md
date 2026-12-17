#### Implement: Phase MCP - Context & GitHub Automation Server

**Overview**

Currently, LLM context for Ontology is assembled statically by editing `prompts/main.yaml` (toggling `manager`, `metrics`, `package`, `source`, `shell`, and `tests` views and writing `@tag` queries) and running `prompts/main.py` to compile a monolithic `prompt.md` via Jinja2 and Panflute. This workflow requires manually pre-selecting every file, doc, and test output before a session starts, and provides no write-back path for committing code or opening pull requests from remote LLM clients.

This phase introduces a **Model Context Protocol (MCP) Streamable HTTP server** hosted on AWS EC2 behind Caddy TLS (`cloud/`). It replaces static context dumps with on-demand **Read Tools** (reusing the `@tag` annotation scanner, AST/Cython docstring extractor, and file/YAML/doc/log readers in `prompts/main.py`), exposes the five development workflow templates (`groom`, `implement`, `cover`, `merge`, `review`) as native **MCP Prompts**, and adds **GitHub Write Tools** so authenticated clients can create branches, commit file changes atomically, and open Pull Requests (MRs) via the GitHub REST API without exposing tokens in chat.

##### Specification

The MCP server runs as an ASGI application (`prompts.mcp:app`) on `127.0.0.1:8000` behind Caddy (`:443 -> 127.0.0.1:8000`, `flush_interval -1` for Streamable HTTP SSE) on an EC2 instance managed by Terraform in `cloud/`.

```mermaid
flowchart LR
    Client[LLM / Gemini MCP Client] -->|HTTPS /mcp + OAuth Bearer| Caddy[Caddy TLS Reverse Proxy]
    Caddy -->|HTTP 127.0.0.1:8000| ASGI[ASGI MCP Server: prompts.mcp_server]

    subgraph Auth & Secrets
        SM_OAuth[AWS Secrets Manager: OAuth Secret]
        SM_GH[AWS Secrets Manager: GitHub Token / App Key]
    end

    subgraph Read Surface
        R1[query / docstring / code / yaml]
        R2[docs / board / bugs / tree / dumps / logs]
        P1[MCP Prompts: groom, implement, cover, merge, review]
    end

    subgraph Write Surface
        W1[create_branch / commit_files / open_pull_request]
    end

    ASGI -->|Validate Token| SM_OAuth
    ASGI --> R1 & R2 & P1
    R1 & R2 & P1 -->|Read-Only Sandboxed FS| Repo[/opt/ontology Working Tree]
    ASGI --> W1
    W1 -->|Authenticate| SM_GH
    W1 -->|Git Data & Pulls API| GitHub[GitHub API: chinchalinchin/ontology]

```

###### Interface Surface

1. **Read Tools** (strictly confined to the `/opt/ontology` repo root with canonical path traversal checks):
    * `query(tags: list[str], strategy: Literal["AND", "OR"] = "AND", roots: list[str] = ["src", "tests/unit", "scripts"])`: Wraps `prompts/main.py:annotations()` to return hierarchically grouped packages, modules, relative paths, and import paths matching `@tag` docstrings.
    * `docstring(path: str)`: Wraps `_docstring()` (AST + Cython `.pyx` fallback) to return a module's docstring and extracted `@tags` without loading the full file body.
    * `code(path: str, start_line: int | None = None, end_line: int | None = None)`: Returns source file content with inferred Markdown typehint (`typehint()`), optionally sliced by line range to conserve context tokens.
    * `yaml(path: str)`: Reads and validates a YAML file under `src/data/`, `src/assets/`, or `prompts/data/`, returning parsed structure or raw text.
    * `docs(path: str | None = None, section: str | None = None)`: Lists or reads Markdown files from `docs/` (including `docs/board/phases/**` and open bug reports).
    * `tree(path: str = ".", max_depth: int = 3)`: Returns a filtered directory listing (mirroring `prompts/main.yaml`'s `shell.directory` excludes).
    * `artifacts(kind: Literal["dump", "log"])`: Wraps `dumps()` and `logs()` to fetch the latest state dump or execution log when present.
2. **Write Tools (GitHub API)**:
    * `branches(prefix: str | None = None)`: Lists remote branches and HEAD SHAs on `chinchalinchin/ontology`.
    * `branch(branch: str, base_branch: str = "main")`: Creates a new ref (`refs/heads/<branch>`) from `base_branch` (rejecting protected targets like `main`).
    * `commit(branch: str, message: str, changes: list[FileChange], base_branch: str | None = None)`: Atomically commits one or more file additions, modifications, or deletions to `branch` using the GitHub Git Data API (Blobs → Tree → Commit → Update Ref), returning the new commit SHA and URL. Hard-blocks direct commits to `main`.
    * `merge(title: str, body: str, head: str, base: str = "main", draft: bool = True)`: Opens a Pull Request (MR) via the GitHub Pulls API (defaulting to `draft=True` for safe review), returning the PR number and HTML URL.
    * `sync(ref: str = "main")`: Runs a read-only `git fetch` and `git checkout` / fast-forward on the EC2 server's `/opt/ontology` checkout so Read Tools reflect newly pushed branches or commits.
3. **MCP Prompts (Development Workflows)**:
    * `groom(phase: str, action: str = "implement")`: Renders `prompts/tasks/iterate/groom.md.j2` with control blocks and `template-backlog.md`.
    * `implement(phase: str, action: str = "implement")`: Renders `prompts/tasks/iterate/implement.md.j2` with quality/change constraints and guidelines.
    * `cover(scope: str | None = None)`: Renders `prompts/tasks/iterate/cover.md.j2` with coverage constraints and fixture/testbed guidelines.
    * `merge(head: str, base: str = "main")`: Renders `prompts/tasks/iterate/merge.md.j2` with `template-merge`.
    * `review(head: str, base: str = "main")`: Renders `prompts/tasks/iterate/review.md.j2` with review guidelines and `template-review`.

##### Architectural Analysis I

Reviewing `cloud/`, `prompts/main.py`, `prompts/main.yaml`, and `docs/board/phases/implement/implement-mcp.md` surfaced several structural defects and design gaps that must be resolved before deployment:

1. **Terraform Stubs in `cloud/`**:
    * No secret is provisioned yet for GitHub API credentials (`github_secret`), and `cloud/variables.tf` does not specify an IAM policy attachment granting the EC2 instance profile `secretsmanager:GetSecretValue` on the OAuth and GitHub secrets.
2. **Bootstrap Gaps in `cloud/user-data/mcp-bootstrap.sh`**:
    * The script creates an empty `/opt/ontology` directory and enables `ontology-mcp.service`, but never clones the repository, installs dependencies (`uv sync --group mcp`), or configures the GitHub secret ARN environment variable.
    * `prompts/main.py` imports `panflute` (which requires the `pandoc` system binary at runtime for `md()`). Either install `pandoc` in `mcp-bootstrap.sh` or decouple the MCP server's shared utilities from `panflute` so the server doesn't fail on import.
3. **Shared Core Refactor vs. Duplication (`prompts/main.py`)**:
    * `prompts/main.py` couples pure utility functions (`annotations`, `_docstring`, `file`, `yamls`, `markdown`, `dumps`, `logs`, `typehint`) with CLI argument parsing and hardcoded local paths in `prompts/data/properties.yaml` (`/Users/gmoore/Home/projects/ontology/`).
    * Extracting these read primitives into a clean internal package (e.g., `prompts/core/` or `prompts/mcp/tools/`) parameterized by `REPO_ROOT` allows both the legacy CLI (`prompts/main.py`) and the MCP server (`prompts/server.py`) to share one source of truth without hardcoded macOS paths.
4. **Security & Write Guardrails**:
    * **Path Traversal**: Every Read Tool accepting a `path` must resolve against `REPO_ROOT` (`Path.resolve().is_relative_to(REPO_ROOT)`) and deny `.git/` and `.env` / secret files.
    * **GitHub Write Scope**: Write tools must use a fine-grained PAT or GitHub App installation token stored in AWS Secrets Manager (scoped strictly to `chinchalinchin/ontology` with `contents: write` and `pull_requests: write`), reject writes to protected branches (`main`), enforce a maximum payload/file count per commit, and support binary files (base64-encoded blobs) so asset tasks like unpacked spritesheets can also be committed via MCP.
    * **OAuth / Transport Auth**: `cloud/outputs.tf` notes `"Streamable HTTP MCP endpoint URL for Gemini Developer Mode"` with `oauth_secret_arn`. The ASGI app must expose the required OAuth 2.1 / Protected Resource Metadata endpoints (`/.well-known/oauth-protected-resource`, `/.well-known/oauth-authorization-server`, `/token`, `/authorize`) or Bearer verification matching the target MCP client.
5. **Branch Freshness**:
    * Because the server reads from `/opt/ontology` on disk while GitHub Write Tools commit via the GitHub API, the local clone can drift from remote branches. Including a `sync_repo(ref)` tool (or reading via GitHub API / `git show <ref>:<path>`) ensures Read Tools can inspect any branch, including `patch/collisions/v2` or newly created task branches.

##### User Review

- Need IAM policy for EC2 MCP server.
- How does the MCP server get packaged and installed onto the EC2?
- Current plan exposes elastic IP. I would like to re-evaluate this plan. Perform some cost analysis and determine the cheapest way to set this up. Lambdas and API gateway may be the way to go.
    - Note: I own chinchalinchin.com and allegany-galactic.space domains, with the Hosted Zones already setup on AWS.
- Layout the full environment for the MCP on the cloud. Determine what resources are necessary, what needs updated in the Terraform modules,
- Assuming Lambdas and API Gateway are the cheapest (which is probably true, in my experience), ensure setup is properly authenticated.
- Will need continuous integration jobs for building the Lambdas and redeploying them. Currently Dockerfile is built on merges to `build` branch. Containerized Lambdas would be ideal, one for each endpoint. Then pipelines for building and pushing to ECRs and redeploying from there.

##### Goals

###### Goal: Decouple Prompt Core & Build MCP Server Package

Extract reusable repository query and template rendering utilities from `prompts/main.py` and build an ASGI Streamable HTTP MCP server (`prompts/server.py` + `prompts/mcp/` package) using the official Python `mcp` SDK (`FastMCP` with Streamable HTTP transport) and `uvicorn` / `httpx`. Add an `[dependency-groups] mcp` group in `pyproject.toml` (`mcp`, `uvicorn`, `httpx`, `boto3`).

###### Goal: Implement Sandboxed Read Tools & Workflow Prompts

Expose `query`, `docstring`, `code`, `yaml`, `docs`, `tree`, and `runtime_artifacts` as typed Pydantic-validated MCP Tools, and expose `groom`, `implement`, `cover`, `merge`, and `review` as MCP Prompts that dynamically render `prompts/tasks/iterate/*.md.j2` with their control blocks and templates (using `REPO_ROOT` instead of hardcoded paths).

###### Goal: Implement Atomic GitHub Commit & PR (MR) Endpoints

Implement an async GitHub REST client (`httpx`) backed by AWS Secrets Manager credentials that exposes `list_branches`, `create_branch`, `commit_files` (supporting both UTF-8 text and base64 binary blobs via the Git Data API), `open_pull_request`, and `sync_repo`. Enforce protected-branch guards so `main` cannot be committed to directly.

###### Goal: Fix & Complete `cloud/` Terraform & EC2 Bootstrap

Repair `cloud/modules.tf` and `cloud/main.tf`, provision both `oauth_secret` and `github_secret` in Secrets Manager, wire the IAM instance profile for read-only Secrets Manager access, and update `cloud/user-data/mcp-bootstrap.sh` to clone `ontology`, install dependencies via `uv`, and start `ontology-mcp.service` cleanly behind Caddy.

##### Tasks

**1. Task: Refactor `prompts/` Core Utilities & Dependency Configuration**

*Objective*: Decouple repo-reading primitives from CLI/local-path assumptions so `prompts/main.py` and the MCP server share a single implementation.

* [ ] Subtask: Add an `mcp` dependency group in `pyproject.toml` (`mcp`, `uvicorn`, `httpx`, `boto3`) and mirror it in `requirements.txt`.
* [ ] Subtask: Extract `annotations`, `_docstring`, `typehint`, `dumps`, `logs`, `markdown`, `yamls`, and safe path-resolution helpers from `prompts/main.py` into `prompts/mcp/repo.py` parameterized by `REPO_ROOT` (defaulting to the repository root, overridable via `ONTOLOGY_ROOT`).
* [ ] Subtask: Update `prompts/main.py` to import from the extracted module and respect `ONTOLOGY_ROOT` while preserving existing CLI behavior.

**2. Task: Implement MCP Server Core, Auth Middleware & Read Tools**

*Objective*: Stand up the Streamable HTTP ASGI server with OAuth/Bearer protection and full read access to source, docs, board, and YAML data.

* [ ] Subtask: Create `prompts/server.py` exposing `app` (ASGI Streamable HTTP mounted at `/mcp`) with a `/healthz` endpoint and OAuth/Bearer token middleware reading secrets from `OAUTH_SECRET_ARN` (via `boto3` with local env-var fallback for development).
* [ ] Subtask: Implement Pydantic-typed Read Tools (`query`, `docstring`, `code`, `yaml`, `docs`, `tree`, `runtime_artifacts`) with strict `REPO_ROOT` path-containment validation and optional `ref` support (`git show <ref>:<path>`) for reading non-default branches.
* [ ] Subtask: Register MCP Prompts (`groom`, `implement`, `cover`, `merge`, `review`) backed by `prompts/tasks/iterate/*.md.j2` and `prompts/tools/manager/views/templates/`.

**3. Task: Implement GitHub API Write Tools (Branch, Commit, PR/MR)**

*Objective*: Enable authenticated MCP clients to commit text/binary changes and open Pull Requests against `chinchalinchin/ontology` via the GitHub API.

* [ ] Subtask: Implement `prompts/mcp/github.py` using `httpx.AsyncClient` authenticated via `GITHUB_TOKEN_SECRET_ARN` (with `GITHUB_TOKEN` env fallback for local testing).
* [ ] Subtask: Implement `branches` and `branch` tools with protected-branch validation (blocking `main`).
* [ ] Subtask: Implement `commit` using the GitHub Git Data API (create blobs with `utf-8` or `base64` encoding → create tree → create commit → update ref) to support multi-file atomic commits including binary assets.
* [ ] Subtask: Implement `merge` (defaulting `draft=True`, targeting `main` unless specified) and `sync` to fast-forward/checkout refs in `/opt/ontology`.

**4. Task: Repair & Complete `cloud/` Terraform & Bootstrap**

*Objective*: Make `cloud/` pass `terraform validate` and deploy a working HTTPS MCP server on EC2.

* [ ] Subtask: Update `cloud/main.tf` backend key from `web/elara/terraform.tfstate` to an Ontology-specific key (e.g., `mcp/ontology/terraform.tfstate`) and remove duplicate `locals`.
* [ ] Subtask: Replace the duplicated `locals` in `cloud/modules.tf` with the actual `module "sg"`, `module "mcp_server"`, `module "oauth_secret"`, and `module "github_secret"` blocks matching your local `terraform/` modules.
* [ ] Subtask: Update `cloud/user-data/mcp-bootstrap.sh` to clone `[https://github.com/chinchalinchin/ontology.git](https://github.com/chinchalinchin/ontology.git)` into `/opt/ontology`, run `uv sync --group mcp`, pass `GITHUB_TOKEN_SECRET_ARN` into `ontology-mcp.service`, and start the service.
* [ ] Subtask: Document deployment, secret population, and client registration steps in `prompts/README.md` (and update outdated sections of `README.md`).

**5. Task: Unit & Integration Tests for MCP Server**

*Objective*: Verify Read Tools, Prompt rendering, path-traversal guards, auth enforcement, and mocked GitHub API commit/PR flows.

* [!] Subtask: Add unit tests in `tests/unit/prompts/test_mcp_read.py` covering `query`, `docstring` (Python + `.pyx`), `code`, `yaml`, `docs`, and path-traversal rejection.
* [!] Subtask: Add unit tests in `tests/unit/prompts/test_mcp_github.py` mocking GitHub API responses for `branch`, atomic multi-file `commits` (text + binary), `merge`, and `main`-branch write rejection.
* [!] Subtask: Add unit tests in `tests/unit/prompts/test_mcp_prompts.py` verifying all five workflow prompts (`groom`, `implement`, `cover`, `merge`, `review`) render cleanly without missing template or file errors.