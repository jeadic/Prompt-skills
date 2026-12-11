---
name: modern-web-design-guidelines
description: >-
  Use when implementing, refactoring, or auditing modern web platform APIs and
  CSS/HTML/DOM patterns (such as popover, <dialog>, CSS anchor positioning,
  container queries, view transitions, light-dark(), oklch(), :user-invalid, or
  Core Web Vitals / INP), checking Baseline browser compatibility and fallbacks,
  or modernizing legacy web code in HTML, CSS, JS, TS, JSX, TSX, Vue, or
  Svelte files. Do not use for general visual aesthetic direction (use
  frontend-design) or general UI/UX and WCAG audits (use web-design-guidelines).
---

# Modern Web Design Guidelines

Offline-first web platform guidance derived from `GoogleChrome/modern-web-guidance` (Apache-2.0 in [LICENSE](./references/guides/LICENSE)). Guides live locally under `references/guides/` and run offline with zero Node.js or network dependency for `search`, `list`, and `retrieve` via [web_guidance_ctl.py](./scripts/web_guidance_ctl.py).

- For visual/aesthetic craft, pair with [frontend-design](../frontend-design/SKILL.md).
- For general UI/UX and WCAG review checklists, pair with [web-design-guidelines](../web-design-guidelines/SKILL.md).

## Workflow

Run commands with `python3` (`py -3` on Windows if `python3` is a stub):

1. **Search offline guides first**:
   - Run `python3 "<skill-dir>/scripts/web_guidance_ctl.py" search "<2-5 word query>"` using generic HTML/CSS/DOM feature nouns (omit framework names like React/Tailwind).
   - If browsing a discipline or if search returns weak matches, check [guide-categories.md](./references/guide-categories.md) or run `web_guidance_ctl.py list -c <category>`.
2. **Retrieve full guide(s)**:
   - Run `python3 "<skill-dir>/scripts/web_guidance_ctl.py" retrieve "<id1,id2>"` (e.g. `ui-components/dialog,ui-behaviors/animate-to-from-top-layer`) before writing implementation code.
   - If a retrieved guide references `npx -y modern-web-guidance@latest retrieve "<slug>"`, run `web_guidance_ctl.py retrieve "<slug>"` offline instead.
3. **Apply Baseline & fallback policy**:
   - Follow [baseline-policy.md](./references/baseline-policy.md): use **Widely Available** features directly; keep the guide's `@supports` or JS feature-detection fallbacks for **Newly/Limited** features unless the project specifies a stricter/newer browser target.
   - Adapt vanilla HTML/CSS/DOM patterns cleanly to the project's framework per [baseline-policy.md](./references/baseline-policy.md).
4. **Optional legacy scan** *(only when user asks for a broad legacy-pattern scan)*:
   - Run `python3 "<skill-dir>/scripts/web_guidance_ctl.py" legacy-scan "<path>" --json` (invokes external `@latest` CLI via `bunx`/`npx` when available); otherwise search and retrieve directly offline.

## Verification

- Confirm every adopted modern API/CSS pattern matches the retrieved guide(s), includes required `@supports`/feature-detection/SSR guards for non-Widely-Available features, and passes the project's lint/typecheck/build.
- *(Skill maintenance only)*: run `web_guidance_ctl.py search "dark mode"` and `retrieve "visual-design/dark-mode"` to verify the offline helper.

