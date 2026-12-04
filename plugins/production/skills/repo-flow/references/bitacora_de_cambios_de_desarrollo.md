# Bitácora de desarrollo

El archivo de historial activo del proyecto se llama `DEV_LOG.md`. En cada cambio confirmado en `develop`, añade al principio una entrada factual y breve:

```markdown
## [AAAA-MM-DD] — Commit: `[hash o pendiente]`
- **Tipo:** Feature | Fix | Refactor | Docs | Chore
- **Resumen:** Qué cambió y por qué.
- **Archivos clave:** `ruta`: detalle breve.
```

No inventes el hash: si aún no existe commit, escribe `pendiente`. No registres datos sensibles, hipótesis como hechos ni trabajo que no se haya realizado. La actualización del log no autoriza a crear un commit. Antes de confirmar, revisa el diff y el contenido staged; añade archivos de forma explícita.
