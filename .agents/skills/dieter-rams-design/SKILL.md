---
name: dieter-rams-design
description: >-
  Applies Dieter Rams' 10 Principles of Good Design ("Less, but better" /
  Weniger, aber besser) to software engineering and interface design. Use when
  designing, building, redesigning, polishing, or auditing any website, web app,
  mobile app, desktop app, design system, or CLI to achieve functional clarity,
  visual restraint, honesty, accessibility, performance, and meticulous craft.
---

# Dieter Rams' 10 Principles of Good Design — Software Edition

> *"Weniger, aber besser"* — **Less, but better.**

Dieter Rams' design philosophy is **not** sterile minimalism or hiding controls behind blank space. It is **functional clarity, honesty, durability, restraint, and precision**. Every element in a software interface must earn its pixels, bytes, and cognitive weight.

---

## Choose an Operating Mode

Select the mode matching the user's request:

- **Build (Greenfield UI / Website / App)**: Follow the [Execution Workflow](#execution-workflow) end-to-end and apply the baseline system in [design-tokens-and-patterns.md](./references/design-tokens-and-patterns.md).
- **Refactor & Subtract (Existing UI)**: Audit the target view(s) first using [audit-rubric.md](./references/audit-rubric.md), cut non-essential chrome and visual noise, fix edge states, then refine hierarchy and tokens.
- **Audit & Critique (Review Only)**: Score the product against all 10 principles using [audit-rubric.md](./references/audit-rubric.md) and return concrete, file- and element-specific fixes prioritized by subtraction and usability impact.

---

## The 10 Principles Translated to Software

For full rationale and before/after examples across web, mobile, desktop, and CLI, read [principles-deep-dive.md](./references/principles-deep-dive.md).

| # | Principle | Software Mandate | Anti-Pattern to Eliminate |
| :- | :-------- | :--------------- | :------------------------ |
| **1** | **Innovative** | Use modern platform capabilities (instant feedback, keyboard ergonomics, sensible defaults, progressive enhancement) to genuinely reduce user effort. | Novelty scroll-jacking, gratuitous 3D/WebGL, reinvented native controls, trendy gimmicks that slow tasks down. |
| **2** | **Useful** | Center every screen on the user's primary job-to-be-done; optimize for scannability, direct manipulation, and fast recovery. | Bloated marketing heroes inside apps, forced onboarding tours, multi-step wizards for single-step actions. |
| **3** | **Aesthetic** | Achieve beauty through proportion, strict spacing rhythm, typographic hierarchy, optical alignment, and restrained color. | Shadow soup, random gradients, inconsistent radii/padding, competing fonts, decorative clutter. |
| **4** | **Understandable** | Make structure and affordances self-explanatory without manuals or tooltips; use clear grouping, visible state, and concrete verbs. | Mystery-meat icons, vague labels ("Submit", "Continue"), hidden interactions, ambiguous active/disabled states. |
| **5** | **Unobtrusive** | Let the chrome recede so user content and data dominate; keep motion brief, functional, and quiet. | Nagging modals, notification badge spam, pulsing CTAs, loud brand chrome competing with user work. |
| **6** | **Honest** | Zero dark patterns. State pricing, limits, latency, permissions, and errors plainly; make undoing/canceling easy. | Fake urgency, asymmetric cancel flows, pre-checked opt-ins, fake progress bars, vague "Oops!" errors. |
| **7** | **Long-lasting** | Build on timeless typography, semantic native primitives, accessible contrast, stable URLs, and clean tokens—not passing visual fads. | Ephemeral UI trends (glassmorphism/neomorphism bloat), novelty display fonts, fragile CSS hacks. |
| **8** | **Thorough down to the last detail** | Design and implement every state—empty, loading, error, overflow, keyboard focus, screen reader, responsive, pluralization. | Happy-path-only UIs, broken tab order, unaligned baselines, clipped text, inconsistent punctuation/units. |
| **9** | **Environmentally friendly** | Minimize compute, bandwidth, battery drain, and visual pollution; ship lean code and respect user system preferences. | Heavy JS bundles for static UI, CPU-burning idle animations, unoptimized media, bloated third-party scripts. |
| **10** | **As little design as possible** | Practice disciplined subtraction: remove any element, border, label, setting, or step whose absence does not harm clarity or function. | Box-in-a-box card nesting, redundant dividers, ornamental icons next to obvious text, unnecessary config flags. |

---

## Execution Workflow

Follow these five steps whenever building or refactoring an interface.

### Step 1: Define the Essential Purpose (Principles 2 & 10)
1. Write down the **single primary action or question** each screen/view answers.
2. Separate **essential elements** (required for the primary task) from **secondary actions** (move to progressive disclosure or quiet utility chrome) and **non-essentials** (delete).
3. Replace multi-field forms or settings screens with smart defaults whenever a safe default exists.

### Step 2: Establish a Restrained Visual System (Principles 3, 5 & 7)
Read [design-tokens-and-patterns.md](./references/design-tokens-and-patterns.md) when setting up or standardizing tokens.
1. **Color Discipline**: Use a calm, high-legibility neutral palette (matte light or matte charcoal dark—never pure harsh `#000000` with `#FFFFFF` glare unless required by high-contrast mode). Reserve **one primary functional accent** for primary actions/focus and **strict semantic accents** (status green, warning amber, destructive red—echoing Braun hardware indicators) only when conveying meaning.
2. **Typography**: Maximum 1 sans-serif family (plus 1 monospace for code/IDs/metrics). Enforce clear size/weight hierarchy, comfortable line length (`55–72ch` for prose), and `font-variant-numeric: tabular-nums` on all numbers, prices, timestamps, and tables.
3. **Spatial Grid**: Lock all spacing, sizing, and padding to a strict `4px` / `8px` scale. Use whitespace and alignment to create grouping before reaching for borders or background fills.
4. **Surface & Elevation**: Prefer flat surfaces separated by subtle hairline `1px` borders or gentle tonal shifts over heavy drop shadows. Never nest more than one elevated card layer.

### Step 3: Craft Self-Explanatory, Honest Interactions (Principles 1, 4 & 6)
1. **Clear Affordances**: Interactive elements must look distinctly interactive and have obvious `:hover`, `:active`, `:focus-visible`, and `:disabled` states. Use native semantic controls (`<button>`, `<a>`, `<input>`, `<select>`, native mobile/OS widgets) first.
2. **Plain Microcopy**: Label buttons with concrete verb + object (`Save changes`, `Delete project`, `Export CSV`). Keep copy concise, direct, and free of marketing hype or cutesy filler.
3. **Honest Feedback**: Show truthful loading states (indeterminate when duration is unknown, determinate only when real progress exists), explicit save/sync status, and actionable error messages stating *what happened* and *how to fix it*.
4. **No Coercion**: Never obscure destructive or billing implications, never pre-check opt-ins, and provide reversible undo or clear confirmation for irreversible operations.

### Step 4: Engineer Every Detail & Conserve Resources (Principles 8 & 9)
Before considering a view implemented, explicitly handle:
- **All UI States**: Default, hover, active, focus-visible, disabled, loading, empty (with clear next action), error (with recovery), and success confirmation.
- **Content Stress Cases**: Zero items, 1 item, 1,000 items; very short and very long strings (graceful wrapping or truncation with full access); narrow mobile to wide desktop viewports; 200% browser zoom.
- **Accessibility**: Semantic landmarks, proper heading order, full keyboard navigation, visible focus rings, WCAG AA+ contrast (`>= 4.5:1` body text, `>= 3:1` UI controls/large text), and `prefers-reduced-motion` compliance.
- **Lean Execution**: Avoid adding heavy dependencies for simple layout/animation; keep animations `100–220ms` using compositor-friendly properties (`transform`, `opacity`); lazy-load non-critical media; eliminate idle animations or unnecessary polling.

### Step 5: Mandatory Subtraction Pass (Principle 10)
Review the finished UI (inspecting the rendered output if browser/preview tools are available, or reviewing the markup/styles carefully) and ask for every element:
1. *Can this container, border, or divider be removed if spacing does the grouping?*
2. *Can this helper text be eliminated by making the label or layout clearer?*
3. *Can this icon be dropped if the text is already clear—or vice versa?*
4. *Is there more than one visually competing primary action on screen?*
5. *Does any visual flourish draw attention away from the user's content?*

Remove everything that fails this test.

---

## Platform Adaptations

Apply the same 10 principles idiomatically to each medium:

- **Websites & Landing Pages**: Lead immediately with clear value and truthful claims; disciplined typographic grid; fast static/server-rendered output; zero auto-playing carousels, cookie dark patterns, or newsletter ambush popups.
- **Web & SaaS Applications**: Quiet neutral chrome; dense-yet-breathable data tables (`tabular-nums`, right-aligned numbers, left-aligned text); predictable keyboard shortcuts; inline feedback over modal spam; stable URLs for every meaningful state.
- **Mobile Apps (iOS / Android)**: Respect platform HIG/Material navigation idioms; ergonomic thumb-zone primary actions (`>= 44x44pt` / `48x48dp` hit targets); crisp haptics/state transitions; offline honesty and battery-conscious sync.
- **Desktop Apps**: Native menu/shortcut conventions; crisp toolbar hierarchy; resilient window resizing; zero custom chrome that breaks OS expectations.
- **CLIs & TUIs**: Clear command hierarchy, predictable flags, scannable aligned output, quiet default verbosity (quiet on success, informative on failure), semantic exit codes, `--json`/pipe friendliness, and `--no-color` respect.

---

## Verification Gate

Before delivering your work, confirm all checks pass:

- [ ] **One clear hierarchy per view**: A single obvious primary action; no competing visual loud spots.
- [ ] **Color & type restraint**: Neutral base, max 1 primary functional accent, semantic status colors only for status, max 2 font families, `tabular-nums` on numbers.
- [ ] **Self-explanatory & honest**: Every control's purpose is clear without hovering; labels use concrete verbs; zero manipulative patterns; honest errors and loading indicators.
- [ ] **Complete state coverage**: Empty, loading, error, disabled, focus-visible, long-text, and responsive states are implemented—not skipped.
- [ ] **Resource & accessibility hygiene**: Lean implementation, contrast meets WCAG AA+, keyboard navigable, respects `prefers-reduced-motion`.
- [ ] **Subtraction pass completed**: Redundant boxes, dividers, shadows, copy, and dependencies have been removed.

---

## References

- [Principles Deep Dive & Before/After Examples](./references/principles-deep-dive.md) — Detailed software translation and anti-patterns for all 10 principles.
- [Design Tokens & Component Patterns](./references/design-tokens-and-patterns.md) — Practical Braun-inspired functionalist CSS/token baseline and component rules.
- [10-Principle Software Audit Rubric](./references/audit-rubric.md) — Structured scoring worksheet for critiquing and refactoring existing websites and apps.
