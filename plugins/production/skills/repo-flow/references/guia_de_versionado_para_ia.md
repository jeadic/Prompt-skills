# Versionado y ramas

## Ramas

- `develop`: integración del trabajo en curso.
- `stable`: código destinado a producción. No se trabaja directamente en ella; recibe una publicación controlada desde `develop`.
- No se hace force-push a `stable` ni se reescribe historial publicado.

Antes de cambiar de rama, confirma rama actual, estado del árbol, remoto y commit. Si hay cambios locales, no los descartes ni los ocultes sin autorización. Si el repositorio no usa estas ramas, no las crees automáticamente: presenta la diferencia y adapta la propuesta al flujo existente.

## Tags

Formato elegido por este proyecto: `V{MAYOR}.0.{INCREMENTO}` (por ejemplo, `V1.0.0`, `V1.0.1`, `V2.0.0`). Comprueba tags existentes y su commit antes de proponer uno. No reutilices ni muevas un tag publicado.

Una corrección o mejora compatible incrementa el último número. Un cambio mayor requiere decisión explícita del usuario y comienza en `Vn.0.0`. Si la compatibilidad no está clara, describe el impacto y pregunta antes de etiquetar.

## Preparar una publicación

Solo cuando el usuario solicite explícitamente publicar o pasar a estable:

1. Confirma `develop` actualizado, árbol limpio y diff revisado.
2. Actualiza `CHANGELOG.md` en `develop` con los cambios reales.
3. Integra `develop` en `stable` mediante el método acordado por el proyecto. Si hay conflicto, detente.
4. Comprueba que el commit de publicación y el tag son los esperados. No crees tags sobre un commit distinto.
5. Publica solo la referencia autorizada: rama y tag concretos. Evita `git push --tags`, que puede enviar tags ajenos a esta publicación.
6. Sincroniza `stable` de vuelta a `develop` solo si el flujo del proyecto lo exige y está dentro de la petición.

No ejecutes `push`, tags ni despliegues si el usuario solo pidió preparar cambios o generar instrucciones.
