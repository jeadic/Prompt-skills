# Prompt-skills

Repositorio personal de *skills* organizadas por categorías como plugins modulares (compatibles con Antigravity y con cualquier agente que use el estándar `SKILL.md`).

## Estructura

```text
Prompt-skills/
├── plugins.json
└── plugins/
    ├── design/
    │   ├── plugin.json
    │   └── skills/
    │       ├── canvas-design/
    │       ├── frontend-design/
    │       ├── modern-web-design-guidelines/
    │       └── web-design-guidelines/
    ├── growth/
    │   ├── plugin.json
    │   └── skills/
    │       ├── ai-seo/
    │       ├── content-strategy/
    │       ├── pricing/
    │       └── seo-audit/
    ├── media/
    │   ├── plugin.json
    │   └── skills/
    │       ├── video-lens/
    │       └── video-use/
    ├── production/
    │   ├── plugin.json
    │   └── skills/
    │       ├── docker-test-lab/
    │       ├── repo-flow/
    │       └── uli/
    ├── security/
    │   ├── plugin.json
    │   └── skills/
    │       ├── code-security-audit/
    │       ├── comment-security-audit/
    │       ├── deep-security-audit/
    │       └── security-audit/
    ├── strict-code/
    │   ├── plugin.json
    │   ├── hooks.json
    │   ├── sidecars/strict_panel/
    │   └── skills/
    │       └── strict-code/
    ├── tools/
    │   ├── plugin.json
    │   └── skills/
    │       ├── agent-browser/
    │       └── docx/
    └── workflow/
        ├── plugin.json
        └── skills/
            ├── cavedeep/
            ├── caveman/
            ├── chat-sync/
            ├── code-model-router/
            ├── find-skills/
            ├── grill-me/
            ├── grill-you/
            ├── memory/
            ├── memory-graf/
            ├── prefold/
            ├── project-flow/
            ├── skill-creator/
            └── tan/
```

## Categorías y Skills

### `workflow`
- **cavedeep**: Modo extremo de ahorro de tokens — solo lo esencial, sin rodeos, sin cierres ni sugerencias extra (`<= 5` líneas por defecto).
- **caveman**: Respuestas ultracondensadas (`lite`/`full`/`ultra`) para ahorrar tokens de salida sin perder precisión técnica.
- **chat-sync**: Sincronización manual (`0` tokens IA) de sesiones de chat Antigravity con Google Drive en la nube (`gdrive` CLI) y registro anti-sobrescritura en `.agents/chat-sync.json` (`export`, `list`, `read`, `import`/`restore`).
- **code-model-router**: Solo bajo invocación explícita — divide diseño/esqueleto (`T1`), código acotado (`T2`) y boilerplate/triaje (`T3`) entre modelos para ahorrar tokens.
- **find-skills**: Búsqueda, auditoría e instalación de skills en registries, Forgejo y Marketplace.
- **grill-me**: Entrevista técnica paso a paso para cerrar decisiones de diseño antes de escribir código.
- **grill-you**: Modo inverso — el usuario entrevista a la IA; bloquea creación/edición de código, responde cada pregunta muy breve con `cavedeep` y espera la siguiente pregunta.
- **memory**: Memoria persistente por proyecto en `.agents/memory.md` (consolida decisiones/comandos con control anti-secretos, presupuesto y preferencia Git al crear).
- **memory-graf**: Grafo estructural AST-only (`graphify-out/`) vía `graphifyy` (0 tokens LLM por defecto) para consultar símbolos, callers y dependencias antes de leer archivos; coordina de forma blanda con `memory`.
- **prefold**: Prepara y ancla la carpeta de un nuevo proyecto mediante entrevista `/grill-me` (ruta, nombre y skill posterior como `repo-flow`).
- **project-flow**: Orquestador explícito por fases (`init` -> `design` -> `context` -> `implement` -> `verify` -> `release`) que enlaza tus skills con perfiles (`full`/`feature`/`release`), saltos automáticos, compuertas humanas y estado persistente en `.agents/project-flow.json`.
- **skill-creator**: Diseño, redacción y auditoría de nuevas skills (`SKILL.md`).
- **tan**: *Take a Note* — anota cambios propuestos para más adelante sin tocar código al momento.

### `design`
- **canvas-design**: Diseño de gráficos/pósters (SVG/PNG/PDF) y renderizado interactivo en HTML5 Canvas.
- **frontend-design**: Diseño UI distintivo y producción frontend sin estética genérica.
- **modern-web-design-guidelines**: Guías offline de APIs web modernas, CSS/HTML/DOM (`popover`, `<dialog>`, Anchor Positioning, View Transitions, CWV/INP) y compatibilidad Baseline (adaptada de `GoogleChrome/modern-web-guidance`).
- **web-design-guidelines**: Checklist de auditoría UI/UX, accesibilidad WCAG, formularios y responsive.

### `growth`
- **ai-seo**: Optimización para buscadores con IA y citabilidad en LLMs (GEO/AEO, `llms.txt`).
- **content-strategy**: Pilares de contenido, clusters por intención de búsqueda y roadmap editorial.
- **pricing**: Estrategia de precios, métrica de valor, tiers SaaS y copy de página de pricing.
- **seo-audit**: Auditoría técnica y on-page de SEO, indexabilidad, Core Web Vitals y schema.

### `media`
- **video-lens**: Resumen estructurado y reporte HTML con timestamps para vídeos de YouTube.
- **video-use**: Edición de vídeo por CLI con `ffmpeg` (cortes de silencio, audio, subtítulos, color).

### `production`
- **docker-test-lab**: Pruebas de funcionamiento, instalación y permisos en contenedores remotos efímeros (o stacks temporales) vía `docker-remote` MCP con entrevista previa `grill-me` y limpieza garantizada (`docker_rm`/`compose_down`).
- **repo-flow**: Gobernanza Git (`develop`/`stable`, tags `Vn.0.x`), `DEV_LOG.md`, `CHANGELOG.md`, OTA, `systemd` y `PENDIENTES.md`.
- **uli**: Universal Linux Installer — genera `install.sh` POSIX portátil (cualquier distro, consola/TTY, init y `root`/`sudo`/`doas`/usuario).

### `security`
- **code-security-audit**: Auditoría paralela en 2º plano (subagentes AppSec/Crypto y DB/Infra) de código, cifrado de credenciales, bases de datos y configuración.
- **comment-security-audit**: Auditoría en 2º plano de comentarios, docstrings y diffs en busca de contraseñas, tokens, URLs internas/credenciales y notas de riesgo.
- **deep-security-audit**: Auditoría integral y endurecimiento (4 subagentes paralelos): auth/RBAC, claves fuera del navegador, HTTPS/HSTS/CORS/CSP/CSRF/cookies, validación servidor, uploads, debug off, deps vulnerables/sin usar, archivos expuestos, historial Git/Forgejo, pruebas negativas de protección e informe de hallazgos/arreglos.
- **security-audit**: Orquestador paralelo que lanza simultáneamente los 3 subagentes especializados (`appsec-crypto`, `db-infra`, `comment-sec`) y consolida un único reporte deduplicado.

### `strict-code`
- **strict-code**: Bloqueo estricto sin dilución para impedir crear/editar código hasta recibir `unlock-code` (con `hooks.json` `PreInvocation` + `PreToolUse` y panel lateral Sidecar en Antigravity).

### `tools`
- **agent-browser**: Automatización web con la CLI `agent-browser` mediante snapshots (`@e1`, `@e2`).
- **docx**: Creación, lectura y edición programática de documentos Word (`.docx`).

## Instalación (Windows / macOS / Linux)

Incluye `install.py` (motor multiplataforma, sin dependencias) y lanzadores `install.ps1` (Windows) / `install.sh` (macOS/Linux):

```bash
# Ver categorías y skills
python install.py --list

# Instalar en todas las IAs detectables (por defecto modo link)
python install.py --target all

# Solo en Antigravity y Claude Code, copiando archivos
python install.py --target antigravity,claude --mode copy

# Filtrar categorías
python install.py --target cursor --categories workflow,tools

# Instalar solo en el proyecto actual (.agents/skills)
python install.py --target project

# Desinstalar
python install.py --target all --uninstall
```

### Lanzadores nativos
- **Windows:** `.\install.ps1 -t all`
- **macOS / Linux:** `./install.sh -t all`

### Destinos soportados
`antigravity` (`~/.gemini/config/plugins.json`), `claude`, `cursor`, `codex`, `gemini`, `windsurf`, `opencode`, `agents` (`~/.agents/skills`), `project` (`./.agents/skills`), `all`.

## Uso manual en Antigravity

Registra la carpeta `plugins` en `~/.gemini/config/plugins.json`:

```json
{
  "entries": [
    { "path": "RUTA/A/Prompt-skills/plugins" }
  ]
}
```

Cada categoría aparecerá como un plugin independiente que puedes activar o desactivar cuando quieras.
