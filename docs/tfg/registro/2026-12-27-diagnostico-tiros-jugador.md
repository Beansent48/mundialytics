# Por qué se quedan cortos los tiros de jugador

- **Fecha:** 2026-12-27
- **Tipo:** diagnóstico
- **Commits:** `6e05fc1`
- **Capítulo de la memoria:** 7 (deriva) y 8
- **Veredicto:** causa encontrada; el modelo desplegado no se ha tocado

## Objetivo

La regla de reajuste marcó «más de 1,5 tiros»: se publica un 22,2 % y ocurre un 28,8 %
en el modelo vigente (n = 833). El sesgo no es nuevo: en vivo la razón
ocurrido/publicado es 1,14 en los dos despliegues anteriores, desde septiembre.

## Diseño

`scripts/player_shots/diagnose.py` ajusta el modelo desplegado con lo que se sabía en
una fecha, publica el once probable de los partidos siguientes y compara. Dos ventanas
de 2026/27 (6.275 casos) y tres de 2024/25 y 2025/26 como control (9.245). Cada precio
se repite quitando una pieza. Es un análisis exploratorio, no pre-registrado.

## Resultado

Razón ocurrido/publicado en «más de 1,5 tiros» (1 = calibrado, IC del 95 %
remuestreando equipos-partido):

| Precio | Control | 2026/27 |
|---|---|---|
| Modelo desplegado | 1,04 [1,00, 1,08] | **1,17 [1,13, 1,22]** |
| Con el pasado llevado al nivel de tiros de esta temporada | 1,05 [1,01, 1,09] | 1,08 [1,03, 1,12] |
| Con el factor de ataque fijo en 1 | 0,97 [0,94, 1,01] | 1,09 [1,04, 1,13] |
| Las dos cosas | 0,98 [0,94, 1,02] | **1,00 [0,96, 1,05]** |

### Causa 1, la nueva: esta temporada se tira más

| Temporada | Tiros por partido | A puerta | Goles |
|---|---:|---:|---:|
| 2023/24 | 26,0 | 9,1 | 2,88 |
| 2024/25 | 24,8 | 8,7 | 2,83 |
| 2025/26 | 25,2 | 8,6 | 2,76 |
| **2026/27** (608 partidos) | **28,2** | **9,6** | **3,03** |

Entre 2014/15 y 2025/26 nunca salió de 23,0 a 26,0. El modelo parte del ritmo de toda la carrera del
jugador, y su forma reciente pesa como mucho la mitad, así que solo recoge parte de
la subida. Ocurre en las cinco ligas.

### Causa 2, la antigua: el factor de ataque recorta siempre

El precio se multiplica por (goles esperados / 1,40) / (xG habitual del equipo / media)
elevado a 0,7. Debería rondar 1 y en promedio vale **0,94 en 2026/27 y 0,95 en el
control**. La causa es la media de xG de referencia: se calcula desde 2014 (1,40 por
equipo) y los equipos generan hoy 1,55, así que casi todos parecen por encima de lo
normal y su precio baja. Con los goles esperados del motor de julio (1,49) se compensaba
en parte; con los del motor desplegado (1,39 a 1,48), no. En los controles casi no se
notaba porque otro error pequeño, de signo contrario, lo tapaba.

> **Corrección del mismo día:** la primera versión de esta ficha culpaba a la constante
> 1,40 de los goles. Los números no cambian; la explicación, sí.

## Descartado

- **Los minutos:** los reales superan a los esperados un 2 % en ambos grupos.
- **El cambio de fuente a ESPN:** sus tiros por jugador suman 14,09 por equipo y
  football-data da 14,08. Understat también coincidía con football-data en 2025/26 (0,998).
- **El peso del xG a 0,70 (v0.75):** el sesgo existía antes. Que ahora parezca mayor
  sale de 833 casos de pocos días.
- **Una idea mía que no se sostuvo:** que el xG de referencia inflado por los tiros
  hundiera el factor. El factor es casi igual en el control.

## Qué quedó fuera

- **Por qué se tira más.** Dos fuentes coinciden, pero las dos podrían beber del mismo
  proveedor: no distingo un cambio del juego de uno de recuento.
- **«Más de 2,5 tiros»** no se corrige del todo en noviembre: la razón baja de 1,31 a
  1,07 con las dos correcciones.
- El ensayo no aplica las plantillas actuales y el PC solo llega a principios de diciembre.
- Corregir solo el nivel no basta, y corregir solo el factor deja los años normales
  ligeramente por encima. Hay que probarlos juntos.
- Un nivel de temporada para los tiros **de equipo** ya se rechazó en v0.56.0 (2/5). Aquel
  ensayo no incluía ninguna temporada con un salto como este.

## Siguiente paso

Un experimento pre-registrado con las dos correcciones, exigiendo que mejore en 2026/27
y no empeore en temporadas normales. El factor también entra en goles y
asistencias, así que hay que medir los tres.
