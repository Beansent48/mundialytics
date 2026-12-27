# Criterio de reajuste y alertas de la deriva

- **Fecha:** 2026-12-27
- **Tipo:** componente
- **Commits:** `0ae4bad` (criterio), `1d9aac1` (primera versión), `6609ce6` (segunda)
- **Capítulo de la memoria:** 7 (apartado 7.4)
- **Veredicto:** adoptada la segunda versión; la primera no cumplió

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

## Resultado de la primera versión: no cumple

`scripts/tfg/simulate_drift_rule.py`, 1.000 temporadas simuladas sobre los 79.464
pronósticos de línea ya evaluados (994 partidos, 64 líneas, 17 semanas):

| Objetivo | Exigido | Medido |
|---|---|---|
| Temporadas con una falsa propuesta de reajuste | ≤ 5 % | **21,9 %** |
| Sesgo de 8 puntos detectado antes de 250 partidos, línea en torno al 50 % | ≥ 80 % | **30,8 %** |
| Lo mismo, línea en torno al 75 % | ≥ 80 % | **41,0 %** |

El aviso simple de |z| ≥ 3 salta en el 50,2 % de las temporadas de un modelo
perfecto: son 64 líneas miradas 17 veces.

**Por qué falla.** Exigir dos mitades no protege: quien llega a z = 3 por azar
suele traer unos 2 de cada mitad. Y el objetivo de detección era imposible con
líneas: con 250 partidos, 8 puntos de sesgo valen de media z = 2,5. Harían falta
unos 580 para ver z ≥ 3 el 80 % de las veces. Es un error de diseño mío, no
de la simulación.

## Segunda versión

**Escrita después de ver el fallo de la primera y antes de medirla.** Los umbrales
salen de la teoría, no de probar valores:

- **Proponer reajuste:** |z| ≥ 4 y con tamaño. Se elimina lo de las dos mitades. En
  una sola mirada, 100 filas (64 líneas y 36 recuentos) a z = 4 dan un 0,6 % de
  falsas alarmas; 17 miradas independientes serían un 10 %, y como cada
  semana contiene a la anterior debería quedar bastante por debajo.
- **La deriva de equipo se busca en los recuentos**, no en las líneas: un recuento
  usa todo el resultado y una línea solo de qué lado cayó.

Objetivos: el mismo 5 % de falsas alarmas, ahora con líneas y recuentos juntos; y
detectar antes de 250 partidos, el 80 % de las veces, un sesgo de 2,2 tiros por
partido, el que tenía el modelo en septiembre. Si vuelve a fallar no habrá tercera
versión sobre estos datos.

## Resultado de la segunda versión: cumple

Mismo guion, 1.000 temporadas, 64 líneas y 36 recuentos juntos:

| Objetivo | Exigido | Medido |
|---|---|---|
| Temporadas con una falsa propuesta de reajuste | ≤ 5 % | **3,3 %** |
| Sesgo de 2,2 tiros por partido detectado antes de 250 partidos | ≥ 80 % | **95,1 %** (85,4 % a los 200) |

El aviso simple (|z| ≥ 3) salta por azar en el 56,2 % de las temporadas. Por eso
se queda en «vigilar».

![Detección](../figuras/tfg-3-deteccion-deriva.png)

## Criterio adoptado

| Estado | Condición, sobre el despliegue vigente | Qué se hace |
|---|---|---|
| Sin datos | menos de 60 casos | esperar |
| Tranquilo | \|z\| < 3 | nada |
| Vigilar | \|z\| ≥ 3 | aviso informativo en la ejecución diaria |
| Proponer reajuste | \|z\| ≥ 4 **y** 2 puntos (o un 3 % en un recuento) | aviso destacado; se abre un experimento |

## Qué dice hoy

Con los datos del PC, y separando por despliegue, de los 10 avisos de la temporada:

- **2 siguen vigentes y proponen reajuste:** los tiros de jugador. Más de 1,5 tiros:
  se publica un 22,2 % y ocurre un 28,8 % (n = 833, z = +5,1). Más de 2,5: 10,2 %
  frente a 14,6 % (z = +4,6).
- **7 están tranquilos** en el último despliegue con resultados. Es el
  anterior al vigente (v0.63.0), porque los tiros de equipo del PC llegan al 3 de
  diciembre.
- **1 sigue sin datos** (faltas en la Serie A, 36 partidos).

Antes del cambio eran 2 vigentes y 8 sin decidir.

## Qué quedó fuera

- **Los jugadores de un mismo partido se simulan como independientes.** No lo son,
  así que las falsas alarmas reales en sus líneas serán algo más frecuentes que el 3,3 %.
- El 1X2 no pasa por esta regla: lo vigila `score_live_track_record.py`.
- La simulación usa los datos con los que se diseñó la segunda versión. Los umbrales
  salen de la teoría, pero la comprobación limpia será la próxima temporada.
- El reajuste de los tiros de jugador, sin abrir.

## Por qué no saltó ninguna alarma

El informe funcionaba y se publicaba cada día. Solo que juzgaba por huella, y una
huella dura una semana: «sin datos aún» parecía prudencia y era un defecto.
