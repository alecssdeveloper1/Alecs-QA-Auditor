# 10-Principle Software Audit Rubric

Use this rubric when asked to review, critique, or refactor an existing website, app, component library, or CLI. Score every principle from **0 to 2** (max **20**), cite concrete file paths/selectors/screens, and prioritize fixes that **subtract clutter and restore clarity** first.

---

## Scoring Scale
- **2 (Exemplary)**: Clearly satisfies the principle with no meaningful regressions.
- **1 (Mixed)**: Functional baseline, but contains avoidable noise, inconsistency, or unpolished edge cases.
- **0 (Violated)**: Actively harms usability, clarity, trust, performance, or craft.

---

## Audit Checklist

### 1. Innovative (0–2)
- Does the UI leverage native platform ergonomics (keyboard shortcuts, instant feedback, responsive layout, sensible defaults) to reduce user effort?
- **Red flags**: Scroll-jacking, novelty menus, heavy gimmicks that delay core tasks, broken native browser behaviors (back button, Cmd-click, text selection).

### 2. Useful (0–2)
- Is the user's primary job-to-be-done immediately accessible and fast to complete?
- **Red flags**: Marketing fluff blocking app views, forced onboarding modals, excessive clicks/steps for frequent tasks, missing bulk/undo capabilities.

### 3. Aesthetic (0–2)
- Are spacing (`4px`/`8px` grid), alignment, typographic scale, `tabular-nums`, radii, and visual rhythm consistent across the view?
- **Red flags**: Inconsistent padding/margins, misaligned icon/text baselines, competing font styles, muddy shadows, haphazard colors.

### 4. Understandable (0–2)
- Can a first-time user predict what every control does without hovering tooltips or reading docs?
- **Red flags**: Mystery-meat icons, vague button labels ("Submit", "OK"), ambiguous active/selected/disabled states, poor spatial grouping.

### 5. Unobtrusive (0–2)
- Does interface chrome recede behind the user's content and work?
- **Red flags**: Competing banners, pulsing CTAs, nagging popups, notification badge spam, loud decorative backgrounds, slow/bouncy transitions.

### 6. Honest (0–2)
- Are pricing, permissions, destructive actions, progress states, and errors communicated truthfully without manipulation?
- **Red flags**: Confirm-shaming, asymmetric cancel flows, pre-checked opt-ins, fake progress bars, vague/cutesy error messages, fake urgency.

### 7. Long-lasting (0–2)
- Will the visual language and architecture age gracefully without relying on passing UI trends or brittle hacks?
- **Red flags**: Trend-chasing glassmorphism/neomorphism with low contrast, novelty display fonts in UI, hard-coded style values instead of semantic tokens, non-semantic `<div>` buttons.

### 8. Thorough Down to the Last Detail (0–2)
- Are empty, loading, error, disabled, overflow/long-text, narrow-viewport, 200% zoom, keyboard focus (`:focus-visible`), and screen-reader states handled?
- **Red flags**: Missing focus rings, blank empty states, clipped text, broken tab order, `1 item(s)` copy bugs, inconsistent capitalization or number formatting.

### 9. Environmentally Friendly (0–2)
- Is the implementation lean in bundle size, network payload, CPU/GPU/battery usage, and visual/cognitive load?
- **Red flags**: Oversized JS dependencies for simple UI, unoptimized images/videos, continuous idle animations, excessive polling, ignored `prefers-reduced-motion`, heavy tracking bloat.

### 10. As Little Design as Possible (0–2)
- Has every non-essential container, border, divider, icon, setting, and line of copy been removed?
- **Red flags**: Nested cards inside cards, horizontal dividers everywhere, decorative icons repeating obvious labels, redundant subheadings, competing CTAs.

---

## Output Format for Audits

Structure audit reports cleanly as:

1. **Scorecard** (compact table: Principle | Score / 2 | Primary Finding).
2. **Top Subtraction Wins** (highest-impact elements, borders, steps, or dependencies to *remove* immediately).
3. **Critical Functional & Honesty Fixes** (usability blockers, dark patterns, missing states, accessibility/contrast failures).
4. **Precision Polish** (spacing grid alignment, typography/tabular-nums, microcopy, performance).

Every finding must cite the exact file, component, or screen element and specify the concrete replacement or deletion.
