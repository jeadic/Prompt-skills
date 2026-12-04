# Prompt-skills

Repositorio personal de *skills* para agentes de IA (compatible con Antigravity como carpeta de skills o como plugin).

## Estructura

```text
Prompt-skills/
├── plugin.json
└── skills/
    ├── agent-browser/
    │   └── SKILL.md
    ├── caveman/
    │   └── SKILL.md
    └── grill-me/
        └── SKILL.md
```

## Skills incluidas

- **agent-browser**: Automatización web con la CLI `agent-browser` mediante snapshots del árbol de accesibilidad (`@e1`, `@e2`).
- **caveman**: Respuestas ultracondensadas para ahorrar tokens de salida sin perder precisión técnica.
- **grill-me**: Entrevista técnica paso a paso para cerrar decisiones de diseño antes de escribir código.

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

