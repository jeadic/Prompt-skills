---
name: web-design-guidelines
description: >-
  Use when reviewing, auditing, or polishing existing web UI code for usability,
  accessibility (WCAG), responsive behavior, forms, typography, and interaction
  edge cases. For Baseline browser APIs or legacy-to-modern web platform
  refactoring, use modern-web-design-guidelines instead.
---

# Web Design Guidelines

Audit web UI code systematically and report concrete, line-referenced fixes.

## Audit Checklist

1. **Accessibility (a11y)**:
   - Semantic HTML (`<button>`, `<nav>`, `<main>`, `<label for=...>`); no clickable `<div>`/`<span>` without role + keyboard handlers.
   - Visible `:focus-visible` outlines, logical tab order, `aria-label` on icon-only buttons, `alt` on meaningful images.
   - Color contrast >= 4.5:1 (text) / >= 3:1 (UI controls); never rely on color alone for state.
2. **Forms & Validation**:
   - Proper `type`, `autocomplete`, `inputmode`, inline error messages linked via `aria-describedby`.
   - Submit button disables or shows pending state during async submit; preserve user input on error.
3. **Layout & Responsiveness**:
   - No horizontal overflow at 320px/375px; touch targets >= 44x44px on mobile.
   - Long text handles truncation/wrapping (`min-w-0`, `break-words`, `tabular-nums` for aligned numbers).
4. **States & Resilience**:
   - Loading skeletons/spinners without layout shift (CLS); explicit empty and error recovery states.
   - Confirmation or undo for destructive actions.
5. **Performance & Motion**:
   - Explicit image dimensions or aspect ratios; `prefers-reduced-motion` respected; animate `transform`/`opacity` rather than layout properties.

## Output Format

Group findings by severity (`Critical` -> `Major` -> `Minor`), citing `file:line`, the issue, and the exact fix.

