# dieter-rams-design

> *"Weniger, aber besser"* — Less, but better.

An open agent skill that applies **Dieter Rams' 10 Principles of Good Design** to software engineering and interface design. Agents can use it when designing, building, refactoring, or auditing websites, web apps, mobile apps, desktop apps, design systems, and CLIs.

---

## Install

Using the Agent Skills CLI (`npx skills`):

```bash
npx skills add FujiwaraChoki/dieter-rams-design
```

Install globally across your machine:

```bash
npx skills add FujiwaraChoki/dieter-rams-design -g
```

Or clone directly into your agent skills directory:

```bash
git clone https://github.com/FujiwaraChoki/dieter-rams-design.git ~/.agents/skills/dieter-rams-design
```

Compatible with Antigravity, Claude Code, Codex, Cursor, OpenCode, and any agent supporting the open `SKILL.md` format.

---

## What It Does

The skill gives coding agents a repeatable, platform-agnostic methodology built on functional clarity, restraint, honesty, accessibility, performance, and subtraction:

- **Build Mode** — Design and implement greenfield websites, apps, components, or CLIs using a 5-step execution workflow and Braun/Vitsœ-inspired baseline tokens.
- **Refactor & Subtract Mode** — Audit an existing interface, strip away redundant chrome, borders, copy, and dependencies, and fix missing edge states.
- **Audit & Critique Mode** — Score any product across all 10 principles (`0–20`) with concrete, file- and element-specific remediation steps.

### The 10 Principles in Software

| # | Principle | Software Mandate |
| :- | :-------- | :--------------- |
| 1 | **Innovative** | Use modern platform capabilities to reduce user effort—never novelty for its own sake. |
| 2 | **Useful** | Center every view on the primary job-to-be-done; optimize task speed and recovery. |
| 3 | **Aesthetic** | Achieve beauty through proportion, `4px`/`8px` grid rhythm, typography, and color restraint. |
| 4 | **Understandable** | Self-explanatory affordances, clear grouping, visible state, and concrete verb labels. |
| 5 | **Unobtrusive** | Let interface chrome recede so user content and work dominate. |
| 6 | **Honest** | Zero dark patterns; truthful loading, errors, pricing, permissions, and easy cancellation. |
| 7 | **Long-lasting** | Timeless typography, semantic native primitives, WCAG AA+ contrast, durable tokens. |
| 8 | **Thorough down to the last detail** | Design every state: empty, loading, error, overflow, keyboard focus, zoom, pluralization. |
| 9 | **Environmentally friendly** | Lean bundles, optimized media, zero idle GPU burn, respect for system preferences. |
| 10 | **As little design as possible** | Run a mandatory subtraction pass before shipping; remove anything that doesn't add clarity. |

---

## Repository Structure

```text
dieter-rams-design/
├── SKILL.md                                 # Core instructions, workflow, and verification gate
└── references/
    ├── principles-deep-dive.md              # All 10 principles with software Before -> After examples
    ├── design-tokens-and-patterns.md        # Light/dark CSS tokens, typography, and component patterns
    └── audit-rubric.md                      # 20-point critique scorecard and remediation template
```

Structured for **progressive disclosure**: agents load only `SKILL.md` by default and pull reference files on demand when needed.

---

## License

[MIT](./LICENSE)
