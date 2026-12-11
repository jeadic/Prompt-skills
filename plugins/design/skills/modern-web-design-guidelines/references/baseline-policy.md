# Baseline Compatibility & Fallback Policy

Default rules for adopting features from `references/guides/`:

## Baseline Tiers

- **Widely Available**: Safe to use directly without fallbacks unless the project declares older browser constraints.
- **Newly Available / Limited Availability**: Follow the retrieved guide's fallback or progressive-enhancement strategy unless the project explicitly opts out via a custom browser policy.

## Custom Project Policies

If the project specifies explicit browser targets (e.g., `Baseline 2024`, `Safari 17.4+`, Electron/Tauri, or "no polyfills — lightweight CSS fallback only"):
- Skip fallbacks for features whose `Baseline since` date meets the target.
- Prefer progressive enhancement (`@supports`, feature detection) over copying heavy polyfills from `node_modules`.

## Common Safe Guards

- **CSS feature gates**: Wrap progressive rules in `@supports (anchor-name: --a)` or `@supports selector(:has(*))`; keep `@starting-style` and `:root` tokens top-level/unscoped.
- **DOM API detection**: Guard newer methods before calling (e.g., `'showPopover' in HTMLElement.prototype`, `'startViewTransition' in document`, `'moveBefore' in Element.prototype`).
- **SSR & frameworks**: Guard `window`/`document`/`HTMLElement` in client effects; cast newly shipped HTML attributes (`popover`, `commandfor`, `interestfor`, `closedby`) when framework TypeScript types lag behind the HTML spec.

