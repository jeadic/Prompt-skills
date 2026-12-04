# Requisitos para actualizaciones OTA

Este documento define controles que debe cumplir un updater. No es un script listo para producción. No ejecutes una plantilla sin adaptar y revisar el entorno.

## Límites de operación

- En producción solo se despliega desde `stable`; rechaza explícitamente cualquier rama o ref distinta. Preferiblemente despliega un tag de release verificado y el commit exacto asociado.
- Antes de modificar archivos, comprueba repositorio, remoto permitido, rama/ref, estado limpio, espacio disponible, permisos y estado del servicio. Si hay cambios locales o el repositorio no coincide con lo esperado, detente.
- No permitas que parámetros HTTP se conviertan directamente en argumentos de shell. Usa llamadas de proceso sin shell, argumentos validados y una lista permitida cerrada.
- Limita una actualización concurrente mediante lock. Registra el resultado sin secretos.
- Verifica la procedencia e integridad del artefacto. Para entornos de mayor riesgo, exige tags firmados o artefactos firmados y valida la firma contra claves confiables.

## Secuencia segura

1. **Preflight:** comprobar autorización del operador, destino, versión, árbol limpio, conectividad y capacidad de disco. No revelar secretos al usuario ni al log.
2. **Respaldo:** identificar datos reales del proyecto: base de datos, archivos subidos, configuración y volúmenes externos. Guardar en ubicación protegida, con permisos restrictivos, espacio suficiente y política de retención. Mantener rutas y metadatos necesarios.
3. **Verificación del respaldo:** comprobar que el respaldo puede leerse y, cuando sea viable, hacer restauraciones de ensayo. No usar una copia de un archivo SQLite activo como garantía de consistencia; usar mecanismo de respaldo consistente o detener escrituras.
4. **Descarga y build:** obtener la ref permitida, verificar commit/tag y ejecutar dependencias/build en un entorno con privilegios mínimos. Los scripts de instalación de paquetes son código ejecutable: usar fuentes confiables y versiones fijadas según la política del proyecto.
5. **Activación:** preferir despliegue atómico (directorio de release nuevo y cambio controlado de enlace/configuración) para reducir el tiempo de indisponibilidad. No modificar archivos de servicio sin preservar y validar su configuración.
6. **Health check:** comprobar disponibilidad, versión/commit servido y funciones críticas con timeout acotado. Un HTTP 200 aislado no demuestra que la aplicación esté operativa.
7. **Rollback:** ante fallo, restaurar código, configuración y datos desde copias consistentes; reiniciar y verificar explícitamente la versión anterior. Si la migración de datos no es reversible, detenerse antes del despliegue o usar migraciones compatibles y planificadas.
8. **Cierre:** registrar resultado y ubicación/identificador del respaldo. Eliminar respaldos sensibles solo conforme a retención aprobada y después de confirmar el resultado.

## Requisitos de API

Un endpoint de actualización requiere autenticación y autorización explícitas, protección CSRF cuando aplique, validación de parámetros, límites de frecuencia, auditoría y respuestas que no filtren rutas o secretos. La aplicación web no debe ejecutar comandos privilegiados con permisos generales. Usa un agente separado con permisos mínimos y una interfaz estrecha.

No aceptes una URL remota arbitraria del cliente: fija el remoto permitido para evitar SSRF o descarga desde repositorios no confiables. No expongas logs completos sin autorización; redacta antes de persistir y antes de devolverlos.

## Criterios de parada

Detente antes de alterar producción si no hay autorización, el destino no es inequívoco, hay cambios locales, la identidad del artefacto no se puede verificar, el respaldo es insuficiente, no existe estrategia de migración compatible o el método de restauración no se ha comprobado.
