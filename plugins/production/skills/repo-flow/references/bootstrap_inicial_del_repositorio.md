# Inicialización de un repositorio

Usa este procedimiento solo si el usuario solicita inicializar el flujo y tras verificar que el repositorio realmente no tiene ramas, tags o registros equivalentes. No dupliques ni sobrescribas convenciones existentes.

## Antes de crear estructura

Confirma raíz, remoto, rama actual, historial, tags y estado del árbol. Presenta el diseño si cambiarlo afectaría a colaboradores o producción. No publiques ramas ni tags sin autorización explícita.

## Elementos que se pueden preparar localmente

- `.gitignore` adaptado al stack; incluye secretos y artefactos propios del proyecto sin ocultar archivos necesarios.
- `DEV_LOG.md` y `CHANGELOG.md` con encabezados y una entrada inicial factual.
- Ramas `develop` y `stable` solo si ese flujo fue elegido para el proyecto.
- Estructura de releases o updater solo después de diseñar datos, permisos, respaldos, health check y rollback específicos del entorno.

Revisa el diff y los archivos staged antes de confirmar. No uses `git add .` como sustituto de esa revisión. La inicialización local no autoriza `push`, publicación de tags ni despliegue.
