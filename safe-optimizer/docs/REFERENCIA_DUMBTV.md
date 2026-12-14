# dumbtv como referencia de estudio

Fuente: https://github.com/humblemuzzu/dumbtv (MIT; catálogo CC BY-SA 4.0). Consultado el 23-oct-2026.
**No se ha copiado código ni listas, ni se ejecuta nada de dumbtv.**

## Lo que aprendemos (y aplicamos en v0.1)
- El AFTMM (mantis, Fire OS 6.7.1.1) figura como *tested* en su catálogo (`catalog/devices/fireos-amazon-aftmm.yaml`).
- Patrón *preflight*: primero una pasada que solo lee y describe el dispositivo → es exactamente v0.1.
- Instantánea previa de ajustes para poder restaurar → se adoptará cuando haya fase de escritura (fuera de v0.1).
- Quirks útiles del AFTMM: `ps` antiguo de toolbox (por eso no usamos `ps`); sin `cmd package install-existing`
  (las apps de sistema solo se deshabilitan, nunca se desinstalan); `com.amazon.firebat` es Prime Video
  (lo marcamos protegido); `com.amazon.vizzini` se reactiva en cada arranque; el mando BLE se desconecta en reposo.
- Su launcher en 6.7.1.1 usa un «Keeper» con UsageStats porque Fire OS 6 no enlaza servicios de accesibilidad de terceros:
  dato relevante para INSTINCT y la fase HOME experimental.

## Límites de esta herramienta
- Bloqueo de actualizaciones OTA (dumbtv lo hace mientras su filtro DNS está activo).
- Filtro DNS (personalDNSfilter + listas HaGeZi).
- Sus listas completas de deshabilitación (~50 paquetes Amazon) y de «protected/starve».
- Cualquier `pm disable-user`, `appops set`, `settings put`, cambio de launcher o reinicio.

La lista blanca de `readonly_guard.py` hace imposible ejecutar estas operaciones desde v0.1, y hay pruebas que lo verifican.
