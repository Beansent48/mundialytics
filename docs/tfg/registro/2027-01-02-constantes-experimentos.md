# Dos experimentos que cambiaban de referencia con la configuración

- **Fecha:** 2027-01-02
- **Tipo:** corrección
- **Versión:** sin versión; no toca el modelo
- **Commits:** rescata `3666aa8`, del PR 28, cerrado sin fusionar
- **Capítulo de la memoria:** 4.7 (amenazas a la validez)
- **Veredicto:** corregido

## Contexto

`scripts/experiment_bivariate_goals.py` y `scripts/draw_deficit/score_trio_forms.py`
leían gamma, rho y temper de la configuración desplegada para interpretar una
caché de lambdas ya calculada. Si alguien cambiaba la configuración, cambiaba la
referencia de los dos experimentos sin que fallara ningún test.

## Hipótesis u objetivo

Que los dos experimentos den lo mismo que hoy, y lo sigan dando si la
configuración desplegada cambia.

## Criterio de éxito

1. Con la configuración actual, salida idéntica antes y después del arreglo.
2. Con la configuración alterada, la salida nueva no cambia y la antigua sí.

## Datos y diseño

Las constantes quedan fijadas en `experiment_bivariate_goals.py` (gamma 1,3, rho
-0,06, temper 1,05) y el otro guion las importa. Se ejecutaron tres órdenes sobre
los 10.403 partidos de la caché: `identity` y `rho` del segundo, `corr` del
primero. La configuración alterada es gamma 1,2, rho -0,03, temper 1,0.

## Resultado

| Orden | Antes y después, configuración actual | Con la alterada, antes | Con la alterada, después |
|---|---|---|---|
| `identity` | idéntica | sin medir | sin medir |
| `rho` | idéntica | cambia | no cambia |
| `corr` | idéntica | cambia | no cambia |

## Veredicto

Corregido. No cambia ninguna cifra publicada ni nada desplegado.

## Qué quedó fuera

- Las demás órdenes de los dos guiones no se ejecutaron.
- No se repitieron los experimentos ni se revisaron sus conclusiones.

## Trampas encontradas

- **La caché no estaba congelada.** El comentario original decía que su trío
  publicado salía del mapa de potencia. Hoy no: se regeneró el 2026-12-07 y
  coincide con el mapa de contraste (diferencia máxima 7e-16, frente a 2,8e-2 con
  el de potencia). Las partes que leen ese trío miden ahora contra el mapa de
  contraste; el comentario lo dice.
- `scripts/experiment_sharpening_draws.py` exige el mapa de potencia y compara el
  trío antes de medir, así que con la caché actual debería detenerse con su aviso.
  No se ha ejecutado.
