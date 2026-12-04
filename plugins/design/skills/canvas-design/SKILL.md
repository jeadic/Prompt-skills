---
name: canvas-design
description: >-
  Use when creating visual graphics, posters, diagrams, or generative art as
  SVG/PNG/PDF assets, or when building interactive HTML5 Canvas / 2D rendering
  experiences in the browser.
---

# Canvas Design

Covers both static visual design artifacts (SVG/PNG/PDF) and interactive HTML5 `<canvas>` rendering.

## Mode Selection

- **Static Visual Asset** (poster, cover, diagram, editorial graphic, print/export) -> Use crisp vector SVG or Python (`PIL`/`reportlab`/`cairosvg`) or HTML-to-PDF/PNG.
- **Interactive Browser Canvas** (data viz, generative animation, drawing/editor, game/simulation) -> Use HTML5 `<canvas>` 2D (or WebGL/Pixi when needed).

## Visual Composition Principles

1. **Spatial discipline**: Generous margins, intentional negative space (30%+), strong focal point, clear alignment grid.
2. **Typography & hierarchy**: Limit to 1-2 font families; treat labels and metadata as quiet architectural details, never cluttered paragraphs.
3. **Palette**: Cohesive 2-4 color palette with calibrated contrast; subtle grain, rules, or geometric motifs over noisy gradients.

## HTML5 Canvas Engineering Rules

1. **HiDPI scaling**: Multiply `canvas.width`/`height` by `window.devicePixelRatio`, keep CSS size in logical px, and call `ctx.setTransform(dpr, 0, 0, dpr, 0, 0)`.
2. **Resize & lifecycle**: Observe container with `ResizeObserver`; cancel `requestAnimationFrame` on unmount and pause when hidden if needed.
3. **Render loop**: Separate state update (`dt` delta-time clamped) from `draw()`; avoid per-frame object/gradient allocations inside hot loops.
4. **Accessibility & fallback**: Provide keyboard controls or ARIA summary/fallback content inside `<canvas>`.

## Verification

- Inspect rendered output visually (screenshot or generated PNG/PDF) to verify margins, text legibility, zero clipping, and crisp DPI scaling.

