---
name: frontend-design
description: >-
  Use when building or redesigning web interfaces, landing pages, dashboards, or
  UI components and the user wants distinctive, production-grade visual craft
  instead of generic AI templates.
---

# Frontend Design

Build intentional, high-craft interfaces. Reject default "AI slop" (generic purple gradients, uniform rounded cards, Inter-everywhere boilerplate).

## Aesthetic Direction (Decide First)

1. **Concept & tone**: Pick one clear visual thesis (editorial, brutalist, tactile utility, luxury minimal, retro-technical, etc.) aligned with the product domain.
2. **Typography**: Pair an expressive display/heading font with a crisp readable body/mono font. Establish strong scale contrast (`clamp()`, tight tracking on large headings, generous line-height on body).
3. **Color system**: Define CSS variables (`--bg`, `--surface`, `--text`, `--muted`, `--accent`, `--border`). Commit to 1 dominant surface + 1 sharp accent; reserve saturation for primary actions and status.
4. **Layout & rhythm**: Break monotony with asymmetry, deliberate whitespace, clear visual hierarchy, and grid discipline instead of identical 3-column card rows.

## Execution Rules

- **Match stack**: Use the project's existing styling system (Tailwind, CSS Modules, vanilla CSS) and component primitives.
- **Real states**: Implement hover, focus-visible, active, disabled, loading, empty, and error states.
- **Motion with purpose**: Prefer subtle CSS transitions or staggered entrance reveals on initial load; respect `prefers-reduced-motion`.
- **Responsive by default**: Verify mobile (375px) and desktop (1280px+) layout integrity with zero horizontal overflow.

## Self-Check

- Contrast >= 4.5:1 for body text, >= 3:1 for large text/controls.
- Clear primary CTA and scannable hierarchy within 3 seconds.
- Zero placeholder copy (`Lorem ipsum`) or broken assets.

