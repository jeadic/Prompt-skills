# Versiones mayores y systemd

Las carpetas `V1/`, `V2/`, etc. son una convención opcional del proyecto, no una obligación universal. Antes de introducirla, comprueba el diseño actual y el impacto en rutas, despliegue, datos, servicio y rollback.

## Selección de versión

No elijas una versión solo por orden lexicográfico ni por ser el directorio con el número más alto. Define un manifiesto o puntero de release activo y comprueba que el artefacto esperado existe y corresponde al commit aprobado. Rechaza nombres de directorio inesperados y enlaces simbólicos fuera de la raíz de releases.

## systemd

- Inspecciona el archivo de unidad efectivo (`systemctl cat` en el host objetivo) y conserva copias de la configuración anterior.
- Prefiere una unidad estable que invoque un enlace `current` o un directorio de release; evita editar `WorkingDirectory` en cada despliegue si no es necesario.
- Si hay que modificar la unidad, valida el cambio, ejecuta `daemon-reload` y verifica estado y logs del servicio. No asumas que `systemctl restart` tuvo éxito.
- Los permisos del agente de despliegue deben limitarse a ese servicio y a rutas concretas; evita `sudo` sin restricciones desde la aplicación web.

El cambio de versión mayor, migración de datos o publicación de una nueva estructura requiere una petición explícita cuando afecte a producción. Coordina su tag y changelog conforme a la guía de versionado.
