<!-- manifest-generator template for SOFTWARE_FACTORY_MANIFEST.md. The factory alone: name no project, domain entity, user role or feature. -->
# Software Factory Manifest: [Factory Name]

## Factory Overview

[One paragraph: the kind of project this factory builds, stated generally (for example "TypeScript web apps with a PostgreSQL database and card payments"); what runs it (a Gas City city, another orchestrator, a written process); and its shape: how many agents, which workflows start work, where people step in.]

## Components

| Kind | Name | Purpose | Source |
|------|------|---------|--------|
| [Agent, Formula, Order, Gate, Pack, Skill, MCP server, Rigs or Other] | [the factory's own name] | [one line] | [the command or file it was read from, "from you", or (proposed)] |

## Required Capabilities

| Capability | Needed because | Provided by | Status |
|------------|----------------|-------------|--------|
| [an action on a kind of thing, such as "apply and roll back PostgreSQL migrations"] | [the trait of the project kind behind it] | [component names, or a component marked (proposed)] | [covered, partial or gap] |

## Workflows

### [Formula or workflow name]

Starts: [what starts it: an order, a person, another workflow]

1. **[Step]**: run by [agent]. Reads: [inputs, and PROJECT_MANIFEST.md sections by name]. Writes: [outputs].
2. **[Step]**: run by [agent]. Reads: [inputs]. Writes: [outputs].

[One block per workflow in use, with as many steps as it has.]

## Gates

| Gate | Position | Kind | Pass condition |
|------|----------|------|----------------|
| [name] | [after which step, in which workflow] | [human approval, automated check or wait] | [criteria; cite Review Standards or Release Criteria in PROJECT_MANIFEST.md by section name] |

## Agent Roles

**[agent]:** "You are the [agent] in this factory. You [role], reading [sections] of PROJECT_MANIFEST.md for project detail."

[One entry per agent in Components.]

## Orchestration

- Starts work: [orders and their triggers, or by hand]
- Failure handling: [as configured, or as the user described it]
- Retries: [attempts per step as configured, or none]
- Branch and merge strategy: [where work happens and how it lands]
- Never automated: [decisions that stay with a person]
