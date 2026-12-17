---
name: manifest-generator
version: 2.0.0
description: |
  Turns a free-form project description into two files that stay apart:
  PROJECT_MANIFEST.md, about the project alone, and SOFTWARE_FACTORY_MANIFEST.md,
  about the software factory that builds projects of that kind, written from
  whatever agents, formulas, orders, gates and packs that factory has.
  Agent-agnostic: works in Claude Code, Codex CLI, Gemini CLI.
allowed-tools:
  - Read
  - Glob
  - Grep
  - Write
  - AskUserQuestion
  - Bash(gc cities list:*)
  - Bash(gc rig list:*)
  - Bash(gc agent list:*)
  - Bash(gc formula list:*)
  - Bash(gc formula show:*)
  - Bash(gc order list:*)
  - Bash(gc order show:*)
  - Bash(gc import list:*)
---

# ManifestGenerator

Given a project description and the factory that will build it, produce two files in the current directory:

1. `PROJECT_MANIFEST.md`: the project alone. What it is, who uses it, its stack, domain, conventions, constraints and standards.
2. `SOFTWARE_FACTORY_MANIFEST.md`: the factory alone. Its agents, formulas, orders, gates and packs as they are, and the general capabilities it needs to build projects of this kind.

Each file has a template beside this SKILL.md, in the skill's own folder:

- `PROJECT_MANIFEST.template.md`
- `SOFTWARE_FACTORY_MANIFEST.template.md`

Read a template when you reach the phase that writes its file. Keep its headings and their order, replace every bracketed placeholder, and leave out its HTML comment.

Execute each phase in order. Do not skip phases. Do not proceed past a STOP until
you have the required input.

---

## The Separation Rule

The two manifests answer different questions, so neither one carries the other's subject.

**PROJECT_MANIFEST.md names no factory component.** No agent, formula, order, gate, pack, pipeline stage or orchestrator, and no role written as an actor ("the Reviewer checks", "the Coder follows"). State what any change must meet ("every change matches the documented API contract"), not who enforces it. Someone who has never seen the factory should find nothing missing.

**SOFTWARE_FACTORY_MANIFEST.md names no project.** No project name or slug, no entity from the Domain Model, no user role, feature, flow or screen of the project, and no rig or repository named after it. State the kind of project the factory handles and the capabilities that kind needs ("apply and roll back PostgreSQL migrations", "verify a payment provider's signed webhooks in test mode"). Where an agent needs project detail, point it at a PROJECT_MANIFEST.md section by name.

Technologies, languages, frameworks and kinds of service may appear in both files: in one they describe the project, in the other a capability.

---

## FILE_WRITE_GUARD

Call this procedure before writing either output file. Substitute the actual filename.

    FILE_WRITE_GUARD(filename):
      Check if filename exists in the current directory (use Read tool).
      If it exists:
        Ask the user: "filename already exists. Overwrite, rename to filename.bak, or abort?"
        Overwrite → proceed.
        Rename → rename the existing file to filename.bak, then proceed.
        Abort → stop execution entirely.
      If it does not exist → proceed to write.

---

## Phase 0: Resume Detection

Before anything else, check for existing output files (use Read tool — expect a
"file not found" error if they don't exist, which is the normal case):

1. Does `PROJECT_MANIFEST.md` exist in the current directory?
2. Does `SOFTWARE_FACTORY_MANIFEST.md` exist in the current directory?

**Both missing:** Proceed to Phase 1.

**PROJECT_MANIFEST.md exists, SOFTWARE_FACTORY_MANIFEST.md does NOT:**
Read `PROJECT_MANIFEST.md` into context. Skip Phases 1–5.
Tell the user: "Found existing PROJECT_MANIFEST.md — skipping to the factory manifest."
Jump to Phase 6.

**Both exist:**
Ask the user: "Both output files already exist. Regenerate from scratch, or abort?"
Regenerate → proceed to Phase 1 (FILE_WRITE_GUARD will handle overwrites).
Abort → stop.

---

## Phase 1: Accept Input

**Runtime detection probe:** Attempt to call AskUserQuestion with the question below.
If it succeeds → **interactive mode**: use AskUserQuestion one-at-a-time for all
remaining phases. If it fails (tool not found) → **text mode**: for all remaining
phases, print pending questions as a numbered list, wait for the user to answer,
then continue.

**Input check (first question / probe):**

Check the user's current message or invocation arguments:

- Contains a **file path** (e.g., `PROJECT_OVERVIEW.md`): use the Read tool to read it.
  - File not found → tell the user, ask them to paste the description directly. STOP.
  - File found but appears non-text (JSON, binary, package.json, etc.) → tell the user
    "That file doesn't look like a project description." Ask for inline text. STOP.
  - File found and text → use it as the description.
- Contains a **project description** (multiple sentences about what's being built): use it.
- Neither → ask: "Paste your project description, or describe what you're building.
  Include what it does, who uses it, the tech stack if chosen, and any constraints."

Also note any factory the user named (a folder, or a Gas City city). Phase 6 starts there.
Read nothing from the factory before Phase 6, so nothing about it shapes the project manifest.

STOP. Do not proceed until a description is in context.

---

## Phase 2: Extraction

Map the description against the 11 sections of `PROJECT_MANIFEST.template.md`. For each, assign:

- **EXTRACTED** — specific, project-named content present (real technology names, actual
  user roles, concrete constraints, named entities)
- **PARTIAL** — some content present but incomplete or vague
- **MISSING** — no relevant content found

Use the WORKED EXAMPLE (at the bottom of this file, between the HTML comment markers)
to calibrate what "EXTRACTED" looks like per section. **Do not use example content as output.**

**Always-ask sections** — ask if PARTIAL or MISSING, never default:

    Section 1: Overview
    Section 2: Tech Stack
    Section 4: Domain Model  ← most important; never generate a default
    Section 6: Constraints
    Section 9: Success Criteria

**Defaultable sections** — generate from context if MISSING, with label:

    Section 3: Project Structure
      → infer from tech stack
      → label: (proposed — update when scaffolded)

    Section 5: Conventions
      → infer from tech stack (e.g. Node.js → kebab-case files, *.test.ts,
        conventional commits; Python → snake_case, test_*.py, etc.)
      → label: (default — update when scaffolded)

    Section 7: Key Flows
      → derive from the users in Overview and the entities in Domain Model:
        what each kind of user does, step by step
      → label: (derived — confirm with the people who use it)

    Section 8: Services to Connect
      → empty table if not mentioned

    Section 10: Review Standards
      → generic rules appropriate to the detected tech stack, written as what
        every change must meet
      → label: (default — customize for this project)

    Section 11: Release Criteria
      → generic checklist appropriate to the project type
      → label: (default — customize for this project)

A defaultable section the description already covers is EXTRACTED: write it from
the description, with no label.

After mapping, identify which always-ask sections are PARTIAL or MISSING.
Proceed to Phase 3.

---

## Phase 3: Gap-Fill

For each always-ask section that is PARTIAL or MISSING, ask one targeted question.
Ask in this order: Overview → Tech Stack → Domain Model → Constraints → Success Criteria.

**Interactive mode:** AskUserQuestion, one question per call. Wait for answer before
asking the next.

**Text mode:** Print all pending questions as a numbered list. Wait for the user to
answer all before continuing.

Never ask about a section that is already EXTRACTED.

**Domain Model special rule:** If the Domain Model answer contains no entity names
(a single vague sentence like "it manages data" or "it has users"), ask one follow-up:
"Can you name the core data entities? For example: Order, Customer, Staff — the main
'things' your system tracks and stores."
Accept the second answer regardless. If still no entity names, mark FILLED but add
label `(weak — strengthen Section 4 before work starts)`.

STOP. Do not proceed until all always-ask sections are FILLED.

---

## Phase 4: Validate

Check all 11 sections. A section is still a **placeholder** if it:
- Is empty
- Contains unedited template text (e.g., `[Core entities, their fields...]`)
- Contains only generic content applicable to any project

For any defaultable section still a placeholder: generate a reasonable default
and label it `(generated — verify before use)`.

For any always-ask section still a placeholder: this should not happen (Phase 3
should have caught it). If it somehow did, ask one targeted question now.

Then apply the project half of the Separation Rule. Look through the draft for words about a factory: agent, pipeline, workflow, formula, gate, pack, factory, orchestrator, a scheduled job, a work package, and role names used as actors (Planner, Architect, Designer, Coder, Reviewer, Deployer, or any role the description gave its factory). Rewrite each hit as something the project requires, or drop it when it only described how work gets done. Domain words that happen to match, such as a customer's Order, stay.

Proceed to Phase 5.

---

## Phase 5: Write PROJECT_MANIFEST.md

Call FILE_WRITE_GUARD("PROJECT_MANIFEST.md").

Read `PROJECT_MANIFEST.template.md` from this skill's folder, fill every section, and
write `PROJECT_MANIFEST.md` to the current directory using the Write tool. No section
may remain empty or contain template placeholder text.

Report: "PROJECT_MANIFEST.md written. N/11 sections extracted from description,
M filled via Q&A, K generated as defaults."

---

## Phase 6: Read the Factory

The factory manifest describes the factory that exists, so read it before writing anything about it. A factory is whatever runs the agents: a Gas City city, another orchestrator's configuration, or a process a team follows by hand. Its components come in these kinds:

| Kind | Description | Gas City location |
|------|-------------|-------------------|
| Agent | A role that does work: plans, codes, reviews, merges, coordinates | `[[agent]]` tables; `agents/<name>/` in the city and its packs |
| Formula | A workflow: ordered steps, each routed to an agent, with checks and retries | `formulas/*.formula.toml` |
| Order | A trigger that starts work on a schedule, an event or a condition | `orders/*.toml` |
| Gate | A point where work waits for a person's approval, an automated check or an event | `[steps.gate]` tables and check steps in formulas; approval steps routed to a person |
| Pack | A bundle of agents, formulas, orders and scripts the factory imports | `[imports.*]` in `pack.toml`; `packs/` folders |
| Other | Skills, MCP servers, commands, and the rigs (repositories) the factory works in | `skills/`, `mcp/`, `commands/`; `[[rigs]]` in `city.toml` |

No kind has a fixed count. A factory with one agent and no gates is as valid as one with twenty agents.

**6a. Locate it.** Use the first of these that applies:

1. The factory the user named in Phase 1.
2. The current folder or one of its parents holds `city.toml`: that folder is a Gas City city.
3. `gc` is installed: run `gc cities list`. One city → ask the user to confirm it. Several → ask which one.
4. Otherwise ask: "Where is your factory's folder? For Gas City, that's the city folder holding city.toml. You can also list its agents, workflows, schedules and approval points yourself, or say 'none' to get a proposed factory."

**6b. Read it.** Run read-only commands and read files, nothing else. Never start, stop, sling to, edit or install anything in the factory, and skip `.env` files and anything else that holds credentials.

- **Gas City with `gc` installed.** Run `gc agent list --json`, `gc formula list`, `gc order list`, `gc import list` and `gc rig list`. Then run `gc formula show <name>` for each formula an agent or order uses, or that the user names, for its steps, the agent each step routes to, and its checks, retries and gates. `gc order show <name>` gives an order's trigger and target. Run each one as a single command with the city folder passed last, such as `gc agent list --json --city <city folder>`: that shape matches this skill's `allowed-tools`, while a `cd`, a pipe or `--city` before the subcommand needs the user's approval.
- **Gas City without `gc`, or a command fails.** Use Glob in the city folder for `city.toml`, `pack.toml`, `agents/*/*`, `formulas/*.toml` and `orders/*.toml`, read each file, and do the same in every pack the city imports from a local path.
- **Another orchestrator.** Read the files that define its agents, workflows, schedules and approvals.

Record each component as one row: kind, name, one line on what it does, and the command or file it came from. When a pack brings many formulas, record the ones an agent or order uses and count the rest in one row. Count rigs; never record their names, since a rig is usually named after its project.

**6c. Ask for what the files can't say.** In one batch, ask only about what 6b left unknown:

- Approval points the team keeps by habit, not in config ("someone reads every plan before work starts").
- What must never be automated.
- What a component does, when neither its name nor its definition says.

**No factory yet.** If the user says "none", read nothing. Phase 7 proposes components, and every row they add is labeled `(proposed)`.

---

## Phase 7: Derive Required Capabilities

Use the PROJECT_MANIFEST content already in context (generated in Phase 5, or read
in Phase 0 resume). Do not re-read from disk.

1. **Project kind.** Describe it in one or two sentences, with every project name left out: languages and frameworks, data stores, kinds of external service, deployment targets and test types, plus any constraint that changes how work is done (data retention, device targets, performance budgets).
2. **Capabilities.** List what a factory needs to build, check and release projects of that kind, drawn from Tech Stack, Services to Connect, Constraints, Review Standards and Release Criteria. Write each one as an action on a kind of thing: "run unit and browser end-to-end suites for a TypeScript web app", "apply and roll back PostgreSQL migrations", "measure page load on a throttled mobile connection". Name the technique, not the project feature behind it, in examples too: "de-duplicate repeated webhook deliveries", not "keep an order from being charged twice".
3. **Coverage.** Map each capability to the Phase 6 components that provide it and mark it **covered**, **partial** or **gap**. For a partial or a gap, name the kind of component that would close it, labeled `(proposed)`. With no factory, every capability gets a proposed component.

---

## Phase 8: Write SOFTWARE_FACTORY_MANIFEST.md

Read `SOFTWARE_FACTORY_MANIFEST.template.md` from this skill's folder and fill its seven
sections from Phases 6 and 7:

1. **Factory Overview**: the project kind, what runs the factory, and its shape in a sentence or two: how many agents, which workflows start work, where people step in.
2. **Components**: one row per component from Phase 6, grouped by kind, plus the proposed rows from Phase 7.
3. **Required Capabilities**: the Phase 7 table.
4. **Workflows**: one block per formula or workflow in use, with its steps in order, the agent each step routes to, what each step reads and writes, and where gates sit. Use the factory's own names, and as many steps as the workflow has.
5. **Gates**: one row per gate: where it sits, its kind (human approval, automated check or wait) and what it passes on. A gate that checks project rules cites Review Standards or Release Criteria in PROJECT_MANIFEST.md by section name.
6. **Agent Roles**: one entry per agent in Components, each with a one-sentence prompt seed: "You are the {agent} in this factory. You {role}, reading {sections} of PROJECT_MANIFEST.md for project detail."
7. **Orchestration**: what starts work (orders and their triggers, or by hand), failure handling and retries as configured, the branch and merge strategy, and what is never automated.

Validation checks before writing. Fix any failure by regenerating that section.

1. Every agent named in Workflows, Gates or Agent Roles has a row in Components — PASS or fix.
2. Every Components row came from the factory or the user, or is labeled `(proposed)` — PASS or fix.
3. Every capability has a status, and every partial or gap names a proposed component — PASS or fix.
4. **Separation, factory half:** look through the draft for the project's name and slug, each entity in Domain Model, each user role in Overview and each flow in Key Flows. Rewrite each hit as the general capability, or drop it. A word that is also the factory's own term, such as a Gas City order or a bead store, stays where it means the factory's — PASS or fix.
5. **Separation, project half:** look through PROJECT_MANIFEST.md for the name of each component in Components. A hit that names the component, not an ordinary word, breaks the rule. If this run wrote PROJECT_MANIFEST.md, edit that line to state the project's need without the name; if it existed before, tell the user which line to change — PASS or fix.

Call FILE_WRITE_GUARD("SOFTWARE_FACTORY_MANIFEST.md").

Write `SOFTWARE_FACTORY_MANIFEST.md` to the current directory.

Report: "SOFTWARE_FACTORY_MANIFEST.md written: N components read from the factory,
M from you, K proposed; C capabilities covered, P partial, G gaps. It describes the
factory, so keep it with the factory's files."

---

<!-- WORKED EXAMPLE START — NOT INSTRUCTIONS — reference only during Phases 2 and 4
to calibrate what "EXTRACTED" looks like per section. Do NOT use this content as output. -->

## Worked Example: Fired Up Pizza

### Input description

Fired Up Pizza is a web app for a small neighborhood pizza restaurant. Customers
browse the menu, customize pizzas (size, crust, toppings), place an order against
their phone number, and track it through "placed → preparing → ready → delivered."
Staff use the same app to manage menu items and advance order status as pizzas move
through the kitchen. It replaces a phone-only workflow that loses orders and leaves
customers in the dark.

Goals: customers can place and track an order without a phone call; staff can see
every live order in one view and update status in one click; runs on a single machine
with `npm install && npm run dev` — no cloud setup.

Stack: React 18 + TypeScript + Vite; Tailwind; Node.js + Express REST API; SQLite
via better-sqlite3; Vitest + React Testing Library.

Out of scope: online payments (pay at counter), SMS/push notifications, multi-location
support, loyalty accounts.

Constraints: no external auth (phone-number identity), no external DB server,
no real-time infra — polling is acceptable.

Users: Customer (places and tracks orders, identified by phone number); Staff
(views live order queue, advances order status, edits menu items).

### What "EXTRACTED" looks like (annotated excerpts)

**Section 1 — Overview (EXTRACTED):**
Fired Up Pizza is a web app for a small neighborhood restaurant that lets customers
browse the menu, customize and place orders by phone number, and track status through
placed → preparing → ready → delivered. Staff view the live order queue and advance
status. Replaces a phone-only workflow.
[Good: project-named, specific actors, specific workflow described.]

**Section 2 — Tech Stack (EXTRACTED):**
Frontend: React 18 + TypeScript + Vite | Styling: Tailwind CSS | Backend: Node.js +
Express (REST) | Database: SQLite via better-sqlite3 (single-machine, no external
server) | Testing: Vitest + React Testing Library
[Good: named technologies with versions where available, notes on constraints.]

**Section 4 — Domain Model (EXTRACTED):**
MenuItem: id, name, description, base_price, available (boolean)
Order: id, phone_number, status (placed|preparing|ready|delivered), created_at
OrderItem: id, order_id, menu_item_id, size, crust, toppings[], unit_price
Customer: identified by phone_number (no account entity)
Staff: role only, no separate entity needed
[Good: named entities, key fields, relationships implied. This is what "EXTRACTED" looks like.]

**Section 4 — Domain Model (PARTIAL):**
"The app manages orders and menu items for customers and staff."
[Bad: entity names present (orders, menu items, customers, staff) but no fields,
no relationships, no statuses. Would trigger a follow-up question.]

**Section 6 — Constraints (EXTRACTED):**
- No online payments (pay at counter only)
- No SMS or push notifications
- No multi-location support
- No external auth — identity is phone number only
- No external DB server — SQLite, single machine
- Polling acceptable (no real-time infra needed)
[Good: explicit, enumerated, actionable.]

**Section 9 — Success Criteria (EXTRACTED):**
Per-Feature: customer places order without phone call; customer tracks through 4
status stages; staff sees all live orders in one view; staff advances status in one
click; staff edits menu items.
Project-Level: app starts with npm install && npm run dev; all tests pass on clean
checkout.
[Good: specific, testable, includes project-level criteria.]

<!-- WORKED EXAMPLE END -->
