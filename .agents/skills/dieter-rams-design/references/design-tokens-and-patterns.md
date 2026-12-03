# Functionalist Design Tokens & Component Patterns

Use these tokens as a **greenfield baseline** (inspired by Dieter Rams' Braun and Vitsœ industrial design discipline: matte neutrals, precision grids, functional signal accents). If working in an existing product with an established brand palette, preserve the brand's identity while enforcing the **same restraint, contrast, spacing, and hierarchy rules**.

---

## 1. Color System (Neutral Canvas + Functional Signal)

In Rams' industrial design (e.g., Braun ET66 calculator, TP1, SK4), ~90–95% of the surface is calm matte neutral. Saturated color is reserved strictly for **functional signal**—identifying the primary action, power/on state, warning, or destructive action.

```css
:root {
  /* Surfaces — warm matte paper/aluminum neutrals (avoid clinical pure-white glare) */
  --surface-canvas: #F5F5F2;      /* App / page ground */
  --surface-elevated: #FFFFFF;    /* Primary work surface / cards / inputs */
  --surface-subtle: #ECECE7;      /* Secondary panels, table headers, wells */
  --surface-hover: #E5E5DF;       /* Quiet interactive hover fill */

  /* Borders — hairline structural precision */
  --border-subtle: #E0E0D9;       /* Hairline dividers, card edges */
  --border-strong: #C4C4BC;       /* Inputs, interactive control outlines */

  /* Ink / Text — high contrast, soft charcoal instead of harsh #000 */
  --text-primary: #181816;        /* Headings, primary content (>= 14:1 on elevated) */
  --text-secondary: #52524C;      /* Labels, metadata (>= 7:1 on elevated) */
  --text-muted: #76766E;          /* Placeholders, disabled hints (>= 4.5:1 on white) */

  /* Functional Signal Accents — use sparingly, never decoratively */
  --accent-primary: #D94E1F;      /* Braun signal orange-red: primary CTA / active focus */
  --accent-primary-hover: #BF4217;
  --accent-on-primary: #FFFFFF;

  /* Semantic Status — only for real state, never ornament */
  --status-success: #2A7B4F;      /* Confirmed / online / Braun green */
  --status-warning: #B8740A;      /* Caution / unsaved / amber */
  --status-danger: #C92A2A;       /* Destructive / error */
  --status-info: #1F5FA8;         /* Informational / active selection */

  /* Focus ring — unmistakable keyboard navigation */
  --focus-ring: 0 0 0 2px var(--surface-elevated), 0 0 0 4px #181816;
}

@media (prefers-color-scheme: dark) {
  :root {
    /* Matte anodized charcoal (inspired by Braun Atelier black series) */
    --surface-canvas: #141413;
    --surface-elevated: #1D1D1B;
    --surface-subtle: #262623;
    --surface-hover: #2F2F2B;

    --border-subtle: #2E2E2A;
    --border-strong: #474741;

    --text-primary: #F2F2EE;
    --text-secondary: #B3B3AA;
    --text-muted: #86867E;

    --accent-primary: #E85D2A;
    --accent-primary-hover: #F26E3D;
    --accent-on-primary: #FFFFFF;

    --status-success: #3FA66C;
    --status-warning: #E09B24;
    --status-danger: #E5484D;
    --status-info: #4D8FD6;

    --focus-ring: 0 0 0 2px var(--surface-elevated), 0 0 0 4px #F2F2EE;
  }
}
```

### Color Rules
- **90 / 8 / 2 ratio**: ~90% neutral surfaces/whitespace, ~8% typography and hairline structure, ~2% functional accent.
- **Never use color alone** to communicate state (pair status colors with text, icons, or shape for color-blind accessibility).
- **Avoid decorative gradients and neon glows** on functional UI chrome.

---

## 2. Typography & Grid Tokens

```css
:root {
  /* Neo-grotesque / humanist clarity — zero novelty fonts */
  --font-sans: "Inter", "Helvetica Neue", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  --font-mono: "IBM Plex Mono", "SFMono-Regular", ui-monospace, Menlo, monospace;

  /* Modular Type Scale (clear hierarchy, no micro-differences like 13px vs 14px) */
  --text-xs: 0.75rem;    /* 12px — dense metadata, badges, table sub-labels */
  --text-sm: 0.875rem;   /* 14px — UI controls, secondary body, tables */
  --text-base: 1rem;     /* 16px — primary body copy */
  --text-lg: 1.25rem;    /* 20px — section headings */
  --text-xl: 1.75rem;    /* 28px — page titles */
  --text-2xl: 2.5rem;    /* 40px — editorial / landing display */

  /* Line Heights */
  --leading-tight: 1.2;  /* Headings */
  --leading-snug: 1.35;  /* UI controls & compact lists */
  --leading-normal: 1.55;/* Body prose */

  /* Strict 4px / 8px Spatial Grid */
  --space-1: 0.25rem;    /* 4px */
  --space-2: 0.5rem;     /* 8px */
  --space-3: 0.75rem;    /* 12px */
  --space-4: 1rem;       /* 16px */
  --space-6: 1.5rem;     /* 24px */
  --space-8: 2rem;       /* 32px */
  --space-12: 3rem;      /* 48px */
  --space-16: 4rem;      /* 64px */

  /* Restraint in Radii & Elevation */
  --radius-sm: 4px;      /* Inputs, buttons, tags */
  --radius-md: 6px;      /* Cards, panels, dialogs */
  --shadow-subtle: 0 1px 2px rgba(24, 24, 22, 0.06);
  --shadow-overlay: 0 8px 24px rgba(24, 24, 22, 0.12);

  /* Crisp Functional Motion */
  --duration-fast: 120ms;
  --duration-base: 180ms;
  --ease-standard: cubic-bezier(0.2, 0, 0, 1);
}

/* Mandatory utility rules */
.tabular {
  font-variant-numeric: tabular-nums;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

### Typography Rules
- **Sentence case** for headings, labels, buttons, and tabs (`Account settings`, not `ACCOUNT SETTINGS` or `Account Settings`). Reserve uppercase `letter-spacing: 0.06em` only for tiny `11–12px` section kickers or table headers if genuinely helpful.
- **Line measure**: Keep long-form text between `55ch` and `72ch`.
- **Tabular numbers**: Apply `tabular-nums` to every metric, price, timestamp, counter, and table column so digits never jitter during updates and columns align vertically.

---

## 3. Component Patterns

### Buttons (Max 3 Hierarchy Tiers + Destructive)
- **Primary** (max **1** per visible focal area): Solid `--accent-primary` or high-contrast `--text-primary` fill.
- **Secondary**: `--surface-elevated` with `1px solid --border-strong` and `--text-primary`.
- **Quiet / Ghost**: Transparent background, `--text-secondary`, subtle `--surface-hover` on hover.
- **Destructive**: Only for irreversible/dangerous actions; never make a destructive button the accidental default focus in a confirmation modal.
- **Sizing**: Minimum `36px` height on desktop, `44px` minimum hit target on touch/mobile.

### Forms & Inputs
- **Visible persistent `<label>`** above or cleanly aligned beside every input—never rely on placeholders as labels.
- **Validate honestly**: Validate on blur or submit (not angrily on the first keystroke); clear error messages immediately as the user fixes them.
- **Explicit optionality**: Mark optional fields `(optional)` if most fields are required, or mark required fields clearly—be consistent across the entire app.
- **Defaults**: Pre-select the safest, most common option to reduce user work.

### Tables & Lists
- Left-align text; right-align numbers, currencies, and durations (`tabular-nums`).
- Avoid zebra striping when generous row padding (`12px` vertical) and subtle `1px solid --border-subtle` horizontal hairlines already guide the eye.
- Keep row actions quiet until hover/focus (while remaining accessible on touch and keyboard).

### Dialogs, Drawers & Feedback
- Use native `<dialog>` or accessible ARIA modal primitives with `Esc` to close, focus trapping, and focus restoration.
- Prefer **inline confirmation or undo toasts** ("Archived 3 items — Undo") over blocking confirmation dialogs for reversible actions.
- Reserve modal dialogs strictly for irreversible actions or focused multi-field creation.

### Empty, Loading & Error States
- **Empty**: One concise sentence explaining what belongs here + one clear primary action to create or import the first item. No cutesy giant mascot illustrations.
- **Loading**: Preserve exact layout geometry (prevent CLS). Use calm static or subtle opacity-pulsing placeholders—never frantic rainbow shimmers.
- **Error**: State (1) what failed, (2) whether user data is safe, and (3) a direct recovery control (`Retry`, `Download backup`, `Edit input`).

### CLI / Terminal Interfaces
- Align columns cleanly with consistent spacing; right-align numeric values.
- Follow the **Rule of Silence** (Unix + Rams): concise output on success, crisp actionable diagnostics on stderr for failures.
- Use color only as semantic signal (green = pass, amber = warning, red = error, dim = secondary metadata), honoring `NO_COLOR` and non-TTY pipes.
