# Vigilancia de los datos: que un fallo silencioso haga ruido

- **Fecha:** 2027-01-02
- **Tipo:** componente
- **Commits:** `11adb13` (qué debe detectar, antes de ejecutar)
- **Capítulo de la memoria:** 7, monitorización
- **Veredicto:** probado en local; falta verlo en la nube

## Contexto

Tres defectos de finales de 2026 duraron semanas con todos los pasos en verde. Los tres se veían
en los datos: la nube escribió «xG del curso 0,0 %» y, en la línea siguiente, «integridad OK». La
comprobación que existía miraba que los ficheros estuvieran, no que sirvieran.

## Hipótesis u objetivo

Una comprobación diaria que avise de ese tipo de fallo sin frenar la publicación.

## Criterio de éxito

Escrito en `scripts/check_data_health.py` antes de ejecutarlo: ningún aviso con los ficheros reales
del 2 de enero, y un error con cada uno de los tres defectos repuestos.

## Datos y diseño

| Comprobación | Umbral | Nivel |
|---|---|---|
| Goles esperados de los partidos del curso | 90 % | error |
| Filas de jugador sin temporada | más del 1 % | error |
| Nivel de goles del registro frente al que dan estos datos | más de 0,01 | error |
| Paso obligatorio fallido | cualquiera | error |
| Paso opcional fallido, salvo tres con causa conocida | cualquiera | aviso |
| Nivel de goles en su tope | 0,90 o 1,10 | aviso |

Corre al final de `update_season.py`. En la nube, un error pone la ejecución en rojo después de
publicar y guardar.

## Resultado

| Caso | Resultado |
|---|---|
| Datos reales del 2 de enero | sin avisos, 24 segundos |
| Goles esperados del curso borrados | error: 0,0 % de 764 partidos |
| 22.001 filas sin temporada | error: 67 % de 32.789 filas |
| Niveles de la nube frente a los locales de ese día | error en las tres ligas con partidos recién registrados |
| Lista de pasos de la nube del 24 de noviembre | cuatro avisos |

Los dos primeros y el tercero se reproducen sobre una copia en memoria de los ficheros reales.

De paso, el cálculo del nivel de goles pasa de bisección a secante: 2,9 segundos frente a 11,7 en
126 partidos, con un error máximo de 6e-9 frente a 8e-5. Es lo que más alargaba la comprobación.

## Veredicto

Cumple el criterio. Con ella, el fallo del 24 de noviembre se habría visto el mismo día.

## Qué quedó fuera

- En el PC el resultado solo queda en el registro del refresco y en `data_health.json`.
- Los umbrales salen de tres incidentes conocidos: no garantizan detectar uno distinto.

## Trampas encontradas

- El resumen de la nube etiquetaba como «SKIP» los pasos opcionales que fallaban. Ahora dice «WARN».
