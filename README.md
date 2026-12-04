# Prompt-skills

Repositorio personal de *skills* para agentes de IA (compatible con Antigravity como carpeta de skills o como plugin).

## Estructura

```text
Prompt-skills/
├── plugin.json
└── skills/
    ├── agent-browser/
    ├── ai-seo/
    ├── canvas-design/
    ├── caveman/
    ├── content-strategy/
    ├── docx/
    ├── find-skills/
    ├── frontend-design/
    ├── grill-me/
    ├── pricing/
    ├── seo-audit/
    ├── skill-creator/
    ├── video-lens/
    ├── video-use/
    └── web-design-guidelines/
```

## Skills incluidas

- **agent-browser**: Automatización web con la CLI `agent-browser` mediante snapshots del árbol de accesibilidad (`@e1`, `@e2`).
- **ai-seo**: Optimización para buscadores con IA y citabilidad en LLMs (GEO/AEO, `llms.txt`, estructura extractable).
- **canvas-design**: Diseño de gráficos/pósters (SVG/PNG/PDF) y renderizado interactivo en HTML5 Canvas.
- **caveman**: Respuestas ultracondensadas para ahorrar tokens de salida sin perder precisión técnica.
- **content-strategy**: Pilares de contenido, clusters por intención de búsqueda y roadmap editorial.
- **docx**: Creación, lectura y edición programática de documentos Word (`.docx`).
- **find-skills**: Búsqueda, auditoría e instalación de skills en registries y Marketplace.
- **frontend-design**: Diseño UI distintivo y producción frontend sin estética genérica.
- **grill-me**: Entrevista técnica paso a paso para cerrar decisiones de diseño antes de escribir código.
- **pricing**: Estrategia de precios, métrica de valor, tiers SaaS y copy de página de pricing.
- **seo-audit**: Auditoría técnica y on-page de SEO, indexabilidad, Core Web Vitals y schema.
- **skill-creator**: Diseño, redacción y auditoría de nuevas skills (`SKILL.md`) ligeras y bien disparadas.
- **video-lens**: Resumen estructurado y reporte HTML con timestamps para vídeos de YouTube.
- **video-use**: Edición de vídeo por CLI con `ffmpeg` (cortes de silencio, audio, subtítulos, color).
- **web-design-guidelines**: Checklist de auditoría UI/UX, accesibilidad WCAG, formularios y responsive.

## Uso en Antigravity

### Opción 1: Registrar en `skills.json` (global o por proyecto)

En `~/.gemini/config/skills.json` (global) o `.agents/skills.json` (proyecto):

```json
{
  "entries": [
    { "path": "~/Prompt-skills/skills" }
  ]
}
```

*(En Windows, usa la ruta real donde clones el repo, con `/` o `\\`.)*

### Opción 2: Como plugin

Copia o registra la raíz del repo en `~/.gemini/config/plugins.json`:

```json
{
  "entries": [
    { "path": "RUTA/A/Prompt-skills" }
  ]
}
```

