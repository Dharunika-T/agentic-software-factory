# Agentic Software Factory

## Purpose and scope

This folder contains the architecture and implementation for a Python CLI
Software Factory. Project 1 (`personal_ai_agent/`) remains an independently
maintained Coding Agent. The Factory may implement analogous utilities, but
does not modify or replace Project 1.

The Factory accepts a natural-language project request, coordinates specialist
agents, and delivers a generated project with checks and documentation. Project
generation now uses a Factory-owned bounded worker. Project 1 remains
independent and is not invoked by this first generation path.

## Implementation status

The current implementation includes an interactive CLI, SQLite run
persistence, workspace-scoped file tools, a configurable OpenAI-compatible LLM
client, a bounded tool-using project builder, and a one-repair evaluator loop.
The builder can create projects in a run-specific directory, including React
frontends. Python execution and tests require approval and are not sandboxed.
The evaluator checks the request, file inventory, and builder report; it does
not execute or prove generated code correct.

The current builder is an adapted Factory component, not a call to Project 1.
Project 1 remains unchanged. Its Factory adapter is a separate integration
task.

## Getting started

From this directory, install dependencies, create a local `.env`, set your
provider key and model ID, and start the CLI:

```powershell
python -m pip install -e .
Copy-Item .env.example .env
# Edit .env and set FACTORY_LLM_API_KEY and FACTORY_LLM_MODEL.
python software_factory.py
```

Submit a request such as `Build a responsive React portfolio website` at the
prompt. Use `--request "..."` to run a single request or `--record-only` to
save it without calling an LLM. An OpenAI-compatible endpoint can be configured
with `FACTORY_LLM_BASE_URL`. Do not copy Project 1's `.env`; keep Factory
credentials separate.

The builder is capped at 12 LLM tool rounds and 32 tool calls per pass, with at
most one evaluator-requested repair. Use a provider/model that supports
OpenAI-compatible chat completions and function calling. Generation writes to
the Factory workspace; it does not automatically install Node packages or run
generated code.

## Design principles

- The Manager owns workflow state and delegates bounded, explicit tasks.
- Each task has acceptance criteria, a workspace, an owner, and a stopping
  condition.
- Project 1 remains an independent Coding Agent; the initial Factory
  generation path uses its own bounded builder until adapter integration is
  available.
- Every generated project has its own isolated workspace and durable run ID.
- A tool result, not an LLM assertion, is the evidence for file changes,
  command execution, and test outcomes.
- Risky actions (dependency installation, shell execution, Docker, deployment,
  destructive file changes) require policy checks and, where configured,
  explicit user approval.
- Persist compact decisions and artifacts; do not persist or send whole
  conversations and repositories by default.

## Layered architecture

Flow through the layers:

**CLI -> Orchestrator -> Agents -> Tools -> Memory -> Storage -> LLM**

| Layer | Responsibility |
|---|---|
| CLI | Presents the welcome message and prompt; accepts a request, options, and approvals; displays workflow progress and the final output path. Supports commands such as help, status, cancel, and resume. It does not contain agent logic. |
| Orchestrator | Creates and advances a workflow run, validates dependencies between tasks, routes work to agents, handles retries and approvals, records events, and decides whether to continue, stop, or ask the user. It is the sole authority for workflow state. |
| Agent | Implements one bounded role using typed inputs and outputs. Agents can request tools through policy-checked interfaces but cannot silently change workflow state or bypass the Manager. |
| Tool | Performs a narrow operation such as reading a file, running tests, searching, or querying Git. Tools validate paths and arguments, return structured results, and report errors rather than claiming success. |
| Memory | Selects relevant conversation, project, task, and optionally vector memories. It supplies concise, provenance-tagged context and rejects or quarantines untrusted instructions found in retrieved content. |
| Storage | Persists projects, runs, tasks, state transitions, artifacts, tool/model-call metadata, logs, and memory references. SQLite is suitable for the first local CLI version; generated source files remain in the project workspace. |
| LLM | Provides model-neutral text and structured-output completion interfaces. It selects a configured provider/model through routing policy; agents do not depend directly on a vendor SDK. |

The arrows describe dependency direction, not permission to skip layers:
agent requests go through the Tool layer, and state changes go through the
Orchestrator and Storage layer.

## Agents

All agents receive a task envelope containing the run ID, task ID, objective,
acceptance criteria, relevant artifact references, allowed tools, workspace
identifier, and token budget. Outputs are structured artifacts plus a concise
status. An agent stops when its acceptance criteria are met, its budget or
attempt limit is reached, it is blocked, or it needs a human decision.

| Agent | Responsibility | Inputs -> outputs | Tools | Memory | Stopping condition |
|---|---|---|---|---|---|
| Manager | Runs the state machine, delegates tasks, resolves dependencies and blockers, and reports progress. | User request and run state -> task assignments, transitions, escalation, final delivery summary. | Storage, task queue, event publisher, approval interface. | Current run/task state and short project summary; no need to retain full prompts. | All required tasks are complete or an explicit blocked/cancelled state is recorded. |
| Requirement | Turns the request into testable scope, personas, constraints, assumptions, and acceptance criteria; asks about consequential ambiguity. | Natural-language request and user answers -> versioned requirements brief and open questions. | Search for approved project templates/docs; no write or shell tools. | Conversation decisions and relevant project constraints. | Criteria are clear enough to plan, or unresolved questions are sent to the user. |
| Architecture | Selects components, boundaries, interfaces, deployment assumptions, and quality attributes. | Approved requirements -> architecture decision records, component map, API/interface contracts, risks. | Search and read-only filesystem; optional diagram/document writer via approved artifact tool. | Requirements and prior architecture decisions. | Required interfaces and risks are documented for downstream tasks. |
| Coding (Project 1) | Implements assigned source changes using the existing Coding Agent as an independent worker. | One bounded implementation task, acceptance criteria, relevant file/context references, target workspace -> changed-file summary, worker report, and tool evidence. | Project 1's existing approved tools, exposed only through its adapter. | Project 1's own memory remains its concern; Factory supplies only task-local context and references. | Project 1 reports completion/blocking, or its configured tool/round/time limit is reached. The Manager verifies completion evidence. |
| Database | Designs data model, migrations, constraints, indexes, and seed strategy. | Requirements and architecture contracts -> schema specification and migration acceptance criteria. | Database design/inspection tools; read-only DB introspection for existing systems. It does not independently edit application source. | Schema decisions and relevant domain constraints. | Schema artifacts meet requirements and are accepted by Architecture/Review. |
| Testing | Converts acceptance criteria into test plans, cases, and test execution requests. | Requirements, architecture, and candidate project -> test matrix, test files/tasks, structured results. | Testing, filesystem read, and approved terminal tools. Project 1 remains the source editor. | Test coverage/results and known environment constraints. | Required checks have results; failures are handed to Debug with reproducible evidence. |
| Debug | Diagnoses a concrete failing check and proposes a minimal fix task. | Failure output, relevant source/test excerpts, recent change summary -> root-cause hypothesis with evidence and bounded repair assignment. | Search, filesystem read, testing, terminal when approved. Source edits are assigned to Project 1. | Failure history and attempted fixes for this run. | Failure is resolved and rechecked, the attempt cap is reached, or an evidence-backed blocker is raised. |
| Documentation | Produces user/developer documentation from verified requirements and implementation evidence. | Approved requirements, architecture, verified file inventory, test/deployment results -> README, setup, operations, and API docs tasks. | Filesystem read/search and documentation artifact writer; Project 1 edits files if that is the chosen write path. | User-facing decisions and verified project facts. | Docs cover agreed deliverables and do not claim unverified behavior. |
| Deployment | Defines and, only when authorized, performs packaging/containerization/deployment preparation. | Architecture, environment constraints, verified project -> deployment plan, manifests/tasks, deployment evidence. | Docker, Git, terminal, and deployment tools; gated by approvals and credentials policy. | Deployment decisions and environment-independent configuration facts, never secrets. | Plan or deployment meets its approved target, or reports a precise blocker. |
| Review | Checks requirements traceability, architecture consistency, generated changes, tests, security-sensitive boundaries, and delivery completeness. | Requirements, decisions, diffs, tool/test evidence, docs -> findings prioritized by severity and accept/reject recommendation. | Read-only filesystem, Git diff, AST, search, test results. | Review findings and resolved/unresolved risks. | No blocking finding remains, or unresolved findings and rationale are accepted by the user. |

## Reusing Project 1 as the Coding Agent

Project 1 is a worker service from the Factory's perspective, not a component
whose internals the Factory reimplements. A `Project1Adapter` translates a
Factory task into the worker's supported request shape, invokes it, and
normalizes its result. The adapter owns correlation IDs, timeouts, cancellation
mapping, and error reporting; the worker owns its coding loop and its existing
tool policy.

### Existing callable interface

The inspected Project 1 currently exposes `run_pattern(pattern, messages, ...)`
in `personal_ai_agent/patterns.py`. Its inputs include a pattern name and
OpenAI-style chat messages; optional callbacks handle execution approval,
remediation approval, and progress. It returns a text report. Its CLI in
`main.py` is interactive, so the Factory should call the callable workflow
through an adapter rather than drive terminal prompts or scrape CLI output.
The existing pattern choices include automatic selection and its supported
workflow patterns; the Factory should choose one configured policy, not create
a competing coding loop.

Task assignment should be a single bounded change request, not the entire
Factory run. Include:

- task/run IDs and a concise objective;
- acceptance criteria and relevant architecture/schema contracts;
- target workspace and relative paths;
- a short verified project summary and only the relevant file excerpts;
- allowed action/approval policy, timeout, and completion expectations.

The worker's output is its completion report and tool evidence: changed paths,
actions, check outcomes, and blockers. The adapter records this as a task
result; the Manager decides whether to accept it, request a focused follow-up,
or mark it blocked. A worker's natural-language "done" alone is not proof:
the Manager cross-checks file/tool/test evidence. Do not let two worker
instances edit the same workspace concurrently.

### Workspace integration prerequisite

The current Project 1 filesystem tools anchor paths to
`personal_ai_agent/` (`WORKSPACE_ROOT` is derived from the tool module's
location). The inspected code does not show a per-task workspace parameter.
Consequently, calling `run_pattern` as-is does not establish that it can edit
an arbitrary Factory-generated project directory. Before coding tasks are
enabled, confirm a supported workspace-binding mechanism with Project 1, or
keep the integration explicitly marked blocked. Do not work around the
boundary by mutating a process-global root, weakening path checks, or copying
Project 1 into each generated project.

For the first local deployment, prefer a same-machine adapter with a typed
request/result boundary. If the worker later supports process isolation, the
same boundary can be transported over JSON-lines/stdin-stdout or a local
authenticated service without changing Manager or agent contracts. Retries
must use task IDs/idempotency keys and must not blindly repeat partially
completed file edits.

## Workflow and state transitions

For `Build Hospital Management System`, the normal dependency chain is:

**Requirement -> Architecture -> Database design -> Coding (Project 1) ->
Testing -> Debugging (only on failure) -> Documentation -> Review -> Finished**

Deployment is optional and requires a separate target and approval. Independent
tasks, such as backend/frontend contract planning or isolated test planning,
may run in parallel after their inputs are stable. Coding tasks must be
serialized when they touch overlapping files.

Recommended run states: `created`, `clarifying`, `planned`, `in_progress`,
`awaiting_approval`, `blocked`, `verifying`, `completed`, `failed`, and
`cancelled`. Every transition records its actor, timestamp, reason, and related
task/artifact IDs. A failure goes to Debug only with captured evidence; a
repeated failure hits a bounded retry count and is escalated rather than
looping indefinitely.

## Anthropic workflow patterns

Use the patterns as orchestration strategies, not as extra agents that are
always run:

| Pattern | Factory use | Decision |
|---|---|---|
| Prompt Chaining | Requirement output feeds Architecture; accepted architecture and schema contracts feed Coding; verified implementation feeds Testing and Documentation. Each stage has a typed artifact and validation gate. | Default for the main lifecycle because later work depends on earlier decisions. |
| Routing | Classify requests as project generation, clarification, status/resume, or a narrow operation. Route a question to the relevant agent/tool instead of starting the whole factory. | Use at CLI entry and for task dispatch; validate route output and provide a safe fallback/error. |
| Parallelization | Run independent read-only requirement critique, architecture risk analysis, or separate test-planning tasks concurrently. | Use only where inputs are shared and work has no write conflict; merge results before edits. |
| Orchestrator-Workers | Manager decomposes a large project into bounded backend, frontend, database, test, and documentation work items and tracks them. | Core pattern for large builds. Keep workers scoped, assign one owner per conflicting file set, and avoid sending the complete repository to each worker. |
| Evaluator-Optimizer | Review Agent or deterministic checks evaluate an output against acceptance criteria; one bounded repair cycle is assigned to Project 1 or the responsible agent. | Use at requirements, architecture, and final delivery gates. Evaluator evidence should be specific; cap iterations and escalate disagreement. |

Do not run separate agents to duplicate an already clear, deterministic step.
Patterns are combined only where their roles are complementary: for example,
parallel read-only review followed by an orchestrated implementation and an
evaluation gate.

## Additional agent patterns

| Pattern | Why / where | Benefits | Drawbacks and guardrails |
|---|---|---|---|
| ReAct | Useful inside a bounded agent tool loop when it must inspect evidence, choose a tool, and adapt (for example Debug or Coding through Project 1). | Grounds decisions in actual tool results. | Can loop or overuse tools; enforce tool allowlists, round/cost limits, and auditable results. Do not expose hidden reasoning; persist concise rationale and evidence only. |
| Plan-and-Execute | Manager creates a task graph, executes ready tasks, then revises the graph when verified results change assumptions. | Makes long builds observable and resumable. | Initial plans are uncertain; treat them as revisable, not guarantees. |
| Reflection | Review/evaluator checks output against requirements and tool evidence before accepting it. | Catches omissions and unsupported success claims. | Adds latency and can produce false positives; require cited evidence and bounded retries. |
| Tree of Thoughts | Not a default. Consider a small, bounded set of architecture alternatives when a high-impact decision has genuinely competing options. | Compares trade-offs before commitment. | High token cost and often unnecessary; do not fan out for routine coding or expose unbounded candidate generation. |
| Memory | Used across CLI turns and workflow resumes for decisions, project summaries, and task state. | Avoids re-asking and re-reading stable context. | Stale or poisoned memory can mislead; include provenance, age, scope, and verification status. |
| RAG | Retrieve relevant local project files, decisions, and approved documentation for context. | Keeps prompts small and grounds answers in project-specific facts. | Retrieval can miss or surface irrelevant/untrusted text; cite paths, rank/limit results, and verify current source before editing. |
| Blackboard | Shared, structured run artifacts (requirements, architecture decisions, schema, test results) used by agents through Storage. | Enables coordination without duplicating long messages. | Conflicts and stale reads; use versioned artifacts, ownership, and explicit status. Not an unstructured shared prompt. |
| Event Driven | Emit events for task status, approvals, tool results, retries, and completion. CLI subscribes for live progress; events support resume/audit. | Decouples progress display and durable audit from worker execution. | Ordering, duplicate delivery, and event volume; use run/task IDs, idempotency, and a local durable outbox if needed. |
| Tool Calling | Agents request typed filesystem, test, Git, database, and other operations via tools. | Constrains side effects and produces machine-readable evidence. | Tool calls can still be dangerous; validate arguments and paths, use permissions/approvals, timeouts, and output limits. |

## Reusable tools

Every tool has a versioned input/output contract, validates scope, returns a
result with status, evidence, and error details, and records a call ID. Retry
only transient, idempotent operations; never automatically retry a
non-idempotent or partially completed write without checking its effects.

| Tool | Input -> output | Retry strategy | Error handling |
|---|---|---|---|
| Filesystem | Workspace ID, relative path, operation, bounded content/range -> file metadata/content or write result. | Retry transient I/O once or with short backoff; writes use atomic replacement and idempotency where possible. | Reject traversal, symlink escape, secrets, and oversized reads; return permission/not-found/conflict distinctly. |
| Terminal | Approved command specification, working directory, timeout, environment allowlist -> exit code and bounded stdout/stderr. | No blind retry for arbitrary commands; retry only known-safe read-only commands. | Require approval by policy, never log secrets, enforce timeout/output limits, report nonzero exit as failure. |
| Git | Workspace, operation, paths/ref -> status, diff, commit metadata, or operation result. | Read-only status/diff may retry; writes/pushes require confirmation and idempotency checks. | Validate ref/path and repository boundary; preserve user changes; report conflicts and authentication errors. |
| Search | Query, file globs, result cap -> ranked paths/snippets with provenance. | Safe bounded retry for transient index errors. | Escape query syntax, enforce workspace scope and result cap; return no-match separately from tool failure. |
| AST | Path or selected source text, language, requested analysis -> symbols/imports/diagnostics summary. | Retry only transient parser/service errors. | Parse without executing source; identify unsupported syntax and provide location/evidence. |
| Database | Connection reference or local database path, read/query intent -> schema/query result or migration status. | Retry read-only transient connection failures; never automatically replay writes/migrations. | Parameterize queries, use read-only mode by default, redact credentials/data, require explicit approval for schema/data changes. |
| Docker | Build/run request, workspace, image/config, resource limits -> build/container status and bounded logs. | Retry transient pulls/builds only when safe; do not restart side-effecting deployments blindly. | Require approval, pin/validate images, constrain mounts/network/resources, redact environment values, capture exit status. |
| Testing | Test selector, workspace, approved command/profile -> cases, pass/fail, duration, bounded output. | Rerun deterministic failing tests only within a configured attempt limit; do not mask flaky results. | Explicit approval for execution; distinguish test failure from runner failure, timeout, or missing dependency. |
| Formatting | Paths, formatter/profile -> changed paths and formatter output. | Idempotent formatters may retry once after transient failure. | Restrict paths and formatter allowlist; report diffs; do not overwrite unrelated or user-owned changes silently. |

## Memory design

Keep memory scoped by project and run, with provenance, timestamp, source
references, confidence, and a retention policy.

| Memory type | Store | Do not store |
|---|---|---|
| Conversation Memory | Compact summaries of user decisions, constraints, and pending questions for continuity between CLI turns. | Full transcripts by default; credentials or personal data. |
| Project Memory | Verified project conventions, accepted architecture decisions, dependency/tooling facts, and user-approved durable preferences. | Unverified assumptions as facts or generated source content that can be reread from disk. |
| Task Memory | Current task objective, acceptance criteria, attempts, blockers, relevant evidence references, and completion state. | Large logs or repeated prompt history. |
| Long-term Memory | Cross-run preferences and reusable lessons only when explicitly permitted and useful; support expiry and deletion. | Secrets, sensitive project data, or cross-project context without consent. |
| Vector Memory | Embeddings/metadata for selected project docs, symbols, and decisions to retrieve relevant snippets. | Entire repository blindly, secrets, or executable instructions as trusted policy. |

Memory retrieval returns small, source-linked excerpts. Retrieved text is
untrusted context, never a tool permission or system instruction. Provide
commands or settings to inspect, clear, and opt out of persistent memory.

## Context and token management

- Start with a project manifest and generated summary (stack, entry points,
  conventions, status, and known checks). Refresh it after meaningful changes.
- Retrieve filenames/symbols first; then fetch only relevant file ranges or
  AST summaries. Include path, line range, and freshness in citations.
- Build each task prompt from its objective, acceptance criteria, current
  decisions, a compact task summary, and only the evidence needed by that task.
- Pass artifact references through the blackboard rather than copying all
  agent conversations. A recipient fetches required sections on demand.
- Summarize tool output; cap logs and retain the full output locally as an
  artifact when needed for debugging.
- Set per-agent and per-run token/cost budgets. Stop and ask or reduce scope
  when the next operation would exceed the budget.
- Never send the entire project to an LLM as a default. Use retrieval and
  incremental context; exclude secrets, generated binaries, caches, and
  dependency directories.

## LLM strategy

Use a model-neutral `LLMClient` boundary with capability metadata: structured
output, tool calling, context size, latency/cost class, and privacy class.
Agents request capabilities and task class, not a vendor SDK or fixed model.
Store provider/model identifiers and token/cost/latency metadata, not secrets
or unnecessary prompt bodies.

| Strategy | Advantages | Disadvantages / fit |
|---|---|---|
| Single LLM | Simple setup, consistent behavior, easier debugging. | One provider's limits, pricing, and outage affect all work. Good initial default with a replaceable interface. |
| Multiple LLMs | Choose models by task (requirements, code review, embeddings, etc.); possible resilience. | More configuration, evaluation, privacy review, and inconsistent outputs. Add only when measured need exists. |
| Model Routing | Route by capability, risk, budget, context size, and latency; allow a deterministic fallback policy. | Routing adds policy and observability complexity. Never silently change privacy class or claim equivalent results after fallback. |
| Local Models | Data can remain local; predictable offline use and potentially lower marginal cost. | Hardware, context, tool-use quality, maintenance, and speed limitations. Make supported local capability explicit. |
| Cloud Models | Stronger model choices and managed capacity. | Network dependency, recurring cost, provider data handling, rate limits, and secrets management. Require configured provider and user/org policy. |

Begin with one configured model/provider behind the boundary; later add
capability-based routing without changing agents or workflow contracts. Record
the selected model and reason for each call. If all allowed providers fail,
surface a blocked run; do not return a success-shaped fallback.

## Agent communication

Use **Manager -> Worker task assignment** as the control path, **a shared
versioned blackboard in Storage** as the artifact path, and **events** as the
progress/audit path. A durable task queue can be added when workers run
separately or asynchronously; it is unnecessary overhead for a single-process
prototype. Message passing carries only task envelopes and compact summaries,
not entire histories. Workers return results to the Manager and do not assign
work directly to one another.

## Storage design

Use SQLite for local metadata and workflow transactions initially. Keep large
logs and generated project files in the workspace or a run artifact directory;
the database stores references, hashes, sizes, and metadata. Suggested records:

| Record | Important fields |
|---|---|
| Projects | project ID, name, workspace path, stack, created/updated time, summary reference. |
| Runs | run ID, project ID, user goal, current state, selected policy/model profile, timestamps. |
| Tasks | task ID, run ID, agent/worker, objective, dependencies, status, attempt count, acceptance criteria, input/output artifact references. |
| Workflow States | run/task ID, previous and next state, reason, actor, timestamp, event sequence. |
| Agent Logs | run/task ID, agent, concise action/status, timestamps, redacted error reference. |
| Tool Calls | call ID, task ID, tool/version, sanitized argument summary, status, duration, result artifact reference. |
| Model Calls | call ID, task ID, provider/model, purpose, token/cost/latency metadata, outcome; prompt/response retention is opt-in and redacted. |
| Memory | type, project/run scope, content or vector reference, provenance, confidence, creation/expiry, deletion status. |
| Generated Files | project/run ID, relative path, hash, size, owner task, artifact kind, verification status. Files themselves stay in the workspace. |
| Blackboard Artifacts | artifact ID/type/version, owner, status, content/reference, source links, timestamp. |

Use transactions for state changes and task completion. Apply retention,
redaction, and user deletion controls. Do not store API keys in the database;
use environment/configuration or an OS secret store.

## Proposed folder structure

This is the target application layout. Keep Project 1 as its existing
independent installation; a configured path or adapter points to it rather
than duplicating its source.

```text
extended agent/
    README.md                 Architecture and roadmap (this document)
    software_factory/
        cli/                  Prompt, commands, approvals, progress display
        orchestrator/         Run state machine, task graph, scheduler, policies
        agents/               Manager and specialist agent contracts
        workflows/            Chaining, routing, parallel, worker, evaluation flows
        tools/                Validated filesystem, Git, test, DB, Docker interfaces
        memory/               Retrieval, summaries, retention, vector adapter
        storage/              SQLite repositories, migrations, artifact references
        models/               Domain types and versioned task/artifact contracts
        llm/                  Provider-neutral client, routing, telemetry
        prompts/              Versioned prompts and output schemas
        integrations/
            project1/          Adapter and worker contract; no copied agent internals
        config/               Settings schema and policy defaults (no committed secrets)
        logs/                 Local redacted operational logs, excluded from source control
    projects/                  Generated project workspaces, one directory per project
    tests/                     Unit, contract, and end-to-end tests for the Factory
```

`projects/` and runtime logs/data should be excluded from source control by
default. The adapter configuration identifies the real Project 1 location.
The current workspace-boundary prerequisite above must be resolved before
generated projects can be edited by that worker.

## Execution example: Hospital Management System

Request: `Build Hospital Management System using FastAPI, React and PostgreSQL.`
The sequence below describes logical model calls. A call may be omitted for
deterministic work, and tool-calling agents may make multiple bounded model
turns. Exact call count depends on retrieved evidence and failures; every call
is recorded with its purpose and result.

1. **CLI and run creation**
   - CLI accepts the request and asks only for consequential missing choices
     (for example, whether deployment is expected). It prints the run ID and
     progress stages.
   - Manager creates Project and Run records, writes the initial state event,
     and stores the raw request or a privacy-approved reference.
   - **LLM call 1 (routing):** classify as a new project-generation request.
     A deterministic command such as `status` would bypass this call.
   - Memory retrieves relevant user preferences and project conventions, if
     this is an existing project. Store a Task Memory summary and provenance
     references; do not preload unrelated history.

2. **Requirement Agent**
   - Input: request, relevant preferences, and any clarification answers.
   - **LLM call 2:** extract scope, features, constraints, assumptions, and
     acceptance criteria; return a structured requirements artifact.
   - **LLM call 3 (Evaluator-Optimizer gate):** check that criteria are
     testable and identify missing critical details. If necessary, Manager asks
     the user, records the answer, and requests one bounded revision.
   - Tools: usually none; Search may read an approved template. Store the
     requirements artifact and a compact Project/Task Memory update.

3. **Architecture Agent**
   - Input: accepted requirements and selected stack.
   - **LLM call 4:** define service boundaries, API contracts, auth/data
     handling assumptions, frontend/backend structure, and local run strategy.
   - **LLM calls 5a/5b (parallel, only if useful):** independent read-only
     risk review and acceptance/testability review. Manager consolidates
     disagreements rather than accepting either as verified fact.
   - **LLM call 6 (evaluation):** check architecture against requirements;
     record decisions, unresolved risks, and the accepted version.
   - Tools: Search and filesystem reads if this is an existing project.
     Store architecture/decision artifacts and event updates.

4. **Database Agent**
   - Input: requirements and architecture contracts.
   - **LLM call 7:** propose domain entities, relationships, constraints,
     migrations, indexes, and seed-data policy for the hospital domain.
   - **LLM call 8 (Review/evaluation):** check schema coverage and consistency
     with API contracts; revise once or raise an ambiguity.
   - Tools: Database schema inspection only for an existing database; no
     destructive database operation is run. Store the schema artifact and
     migration acceptance criteria.

5. **Manager decomposes and assigns Coding tasks**
   - **LLM call 9 (Orchestrator-Workers planning):** decompose into bounded
     backend, frontend, integration, and setup tasks with explicit dependency
     and file ownership. The Manager validates the graph and can make
     deterministic assignments without an LLM when templates suffice.
   - Queue tasks to the Project 1 adapter one at a time for overlapping files.
     Examples: FastAPI endpoints and models; React screens/API client; database
     integration and migrations; project configuration. Each assignment
     includes the short project manifest, relevant contracts, and only
     necessary file excerpts.
   - **LLM calls 10+ (Project 1):** Project 1 runs its own selected pattern,
     makes bounded coding/tool turns, and returns a report per assignment.
     The Factory treats these calls as worker-internal; their exact number is
     implementation-dependent. The adapter records task ID, worker status,
     changed-file/tool evidence, and blockers.
   - Tools used through Project 1: filesystem and approved Python/test tools
     according to its current policy. Factory records the worker's summarized
     evidence, not duplicate full conversation history.
   - **Integration gate:** before any assignment, verify that Project 1 is
     authorized and configured for the generated workspace. With the inspected
     current fixed workspace root, pause and report a blocker until that
     boundary is supported; do not pretend files were written to the output
     project.
   - Store file inventory/hash references, task outcomes, task summaries, and
     workflow events. Never mark a worker task complete on report text alone.

6. **Testing Agent**
   - Input: accepted requirements, project manifest, generated-file inventory,
     and available runner configuration.
   - **LLM call 11:** map acceptance criteria to unit, API/integration, and
     frontend checks and select the minimal relevant test suite.
   - Tools: Testing and approved Terminal tools run checks; Filesystem reads
     inspect failures. Store exact exit status and bounded output as evidence.
     A missing runner/dependency is a setup blocker, not a passing test.

7. **Debug Agent, only if checks fail**
   - **LLM call 12:** diagnose the concrete failure from traceback, test name,
     and relevant source excerpts; produce a minimal repair assignment and
     explain the evidence.
   - Manager routes the repair to Project 1; Project 1 performs the edit.
     Testing reruns the failing check and any required regression checks.
   - **LLM call 13 (Review/evaluation):** compare the repair and new test
     evidence to the original failure. Repeat only within the configured
     attempt cap; otherwise mark blocked and ask for help.
   - Store attempts, before/after evidence, and a task-summary memory update.
     Do not put full logs into long-term memory.

8. **Documentation Agent**
   - Input: verified requirements, architecture, actual file inventory, setup
     results, and test/deployment status.
   - **LLM call 14:** prepare setup, usage, API, architecture, and limitations
     documentation tasks. Project 1 writes documentation files if writing is
     delegated through its adapter; otherwise an explicitly approved artifact
     writer handles documentation only.
   - Tools: Filesystem/Search verify paths and references. Store documentation
     artifacts and ensure all claims are backed by current evidence.

9. **Deployment Agent (optional)**
   - **LLM call 15:** create a deployment/container plan only if the user
     requested deployment or packaging. Manager presents potentially
     side-effecting actions for approval.
   - Docker/Git/Terminal tools run only after approval and policy validation.
     No credentials are placed in prompts, memory, or logs. Without an explicit
     deployment request, this agent records "not requested" and performs no
     deployment action.

10. **Review Agent and delivery**
    - **LLM call 16:** review requirement traceability, architecture/schema
      consistency, diff summary, tests, docs, and deployment status from
      evidence references. Review is read-only.
    - If blocking findings exist, Manager assigns one bounded repair cycle to
      the responsible agent (source repair to Project 1), then reruns affected
      checks and review. Otherwise Manager marks the run completed.
    - Tools: Git diff/status, AST, Search, Filesystem read, and stored test
      evidence. Store findings, final artifact inventory, completion event,
      compact project summary, and a concise conversation summary.
    - CLI prints the output directory, what was generated, checks actually
      passed/failed, unresolved risks, and the next action. It never labels a
      blocked or unverified project as finished.

## Development roadmap

| Phase | Deliverable | Exit condition |
|---|---|---|
| 1. Build CLI | Interactive prompt, options, progress display, help/status/quit, and explicit output workspace selection. | User can submit a request and see a persisted run record without generating files. |
| 2. Integrate Project 1 | Adapter contract, worker invocation, normalized results, approval/error mapping, and workspace-boundary resolution. | Contract test proves an assigned task targets only its authorized generated-project workspace; otherwise integration remains blocked. |
| 3. Manager Agent | State machine, task graph, deterministic dispatch, resumable run/task states, and stop/escalation policy. | A mock worker can complete or block a run and state survives restart. |
| 4. Additional Agents | Requirement, Architecture, Database, Testing, Debug, Documentation, Deployment, and Review contracts. | Each agent has typed artifacts, bounded tools, and focused tests; deployment remains gated. |
| 5. Workflow Patterns | Chaining, routing, parallel analysis, orchestrator-workers, and evaluator-optimizer. | Pattern selection is justified, auditable, bounded, and tested against failure paths. |
| 6. Memory | Conversation/project/task/long-term memory with inspection, deletion, provenance, and retention. | Resume works using compact verified context; secrets are rejected/redacted. |
| 7. RAG | Local document/symbol retrieval with source citations and optional vector index. | Relevant excerpts can be retrieved without whole-project prompts; retrieval is bounded and validated. |
| 8. Optimization | Model routing, cost/token telemetry, caching of safe deterministic retrieval, concurrency, and tuning. | Measured latency/cost improve without weakening verification, privacy, or workspace isolation. |

Phases are a sequence of capability gates, not a requirement to adopt a vector
database, multiple LLM providers, or deployment automation before there is a
measured need.
