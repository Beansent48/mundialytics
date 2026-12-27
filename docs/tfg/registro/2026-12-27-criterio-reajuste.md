# Criterio de reajuste y alertas de la deriva

- **Fecha:** 2026-12-27
- **Tipo:** componente
- **Commits:** `@@`
- **Capítulo de la memoria:** 7 (apartado 7.4)
- **Veredicto:** en curso

## Contexto

El informe diario (`scripts/report_market_drift.py`) avisa cuando lo pronosticado
y lo ocurrido se separan (|z| ≥ 3 con 60 casos o más), y juzga cada aviso en la
versión de modelo más reciente. Tiene tres huecos:

1. **No decide.** Dice que hay deriva, no qué hacer con ella.
2. **Casi siempre responde «sin datos aún».** Identifica la versión por la huella
   (`model_fp`), que cambia en cada reajuste con datos nuevos aunque el modelo sea
   el mismo. En la ejecución local de hoy, 8 de 10 avisos quedan sin decidir; en
   la nube, con datos hasta el 21 de diciembre, la huella que juzga tiene 39 partidos.
3. **No avisa a nadie.** Escribe un JSON y la ejecución sale en verde.

## Criterio

**Escrito antes de simular nada.** No es ciego del todo: los avisos vigentes de
esta temporada ya se habían visto (los tiros de jugador, entre ellos).

La unidad de juicio pasa de la huella al **despliegue**: un cambio del modelo, no
un reajuste con datos nuevos. Sobre el despliegue vigente:

| Estado | Condición | Qué se hace |
|---|---|---|
| Sin datos | menos de 60 casos | nada; esperar |
| Tranquilo | \|z\| < 3 | nada |
| Vigente | \|z\| ≥ 3 | aviso visible en la ejecución diaria; se investiga la causa |
| Proponer reajuste | vigente **y** persistente **y** con tamaño | se abre un experimento |

- **Persistente:** partidos los casos en dos mitades por fecha, las dos se desvían
  hacia el mismo lado con |z| ≥ 2.
- **Con tamaño:** al menos 2 puntos porcentuales en una probabilidad, o un 3 % en
  un recuento por partido.
- **Proponer no es desplegar.** El cambio sigue la regla de siempre: validación
  temporal y mejora en la mayoría de temporadas.

## Criterio de éxito de la regla

Con resultados simulados sobre los pronósticos reales de esta temporada, mirando
el informe una vez por semana y contando el curso entero como un solo despliegue
(el caso con más ocasiones de equivocarse):

1. **Falsas alarmas:** con un modelo perfectamente calibrado, «proponer reajuste»
   salta en alguna línea en **como mucho el 5 %** de las temporadas simuladas.
2. **Detección:** un sesgo como el de los tiros de septiembre (8 puntos en una
   línea de partido) se detecta en **al menos el 80 %** de las simulaciones antes
   de los 250 partidos.

Si no se cumple alguna, se publica tal cual y la regla no se retoca sobre los
mismos datos sin decirlo.
