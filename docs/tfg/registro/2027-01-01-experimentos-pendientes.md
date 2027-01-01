# Experimentos pendientes: eventos y recalibración

- **Fecha:** 2027-01-01 (guiones del 25 de noviembre al 1 de diciembre de 2026)
- **Tipo:** experimento
- **Capítulo de la memoria:** 9
- **Veredicto:** mezcla de amarillas europeas confirmada sin fuga; el resto, rechazado. Nada desplegado

## Contexto

Nueve guiones de noviembre y diciembre seguían sin subir y la mayoría sin resultado
registrado. Se han revisado y ejecutado de nuevo todos menos el de fuerza dinámica, que ya
sustituyó O5 ([resultados](2026-12-26-o5-resultados.md)).

## Criterio de éxito

- **Amarillas europeas y faltas con valor de plantilla:** escrito en el guion antes de
  ejecutar la versión corregida, pero después de ver la original.
- **El resto:** no consta ninguno anterior a la primera ejecución. Se aplica el habitual del
  proyecto: mejorar en al menos 4 de 5 temporadas.

## 1. Amarillas europeas: la prueba tenía una fuga

`scripts/experiment_euro_yellows_wf.py` justificó la mezcla desplegada en v0.75.0. Ajustaba
el modelo doméstico una sola vez, con todos los partidos, y lo evaluaba en temporadas que
ese ajuste ya había visto. Además, el guion no incluía la mezcla desplegada ni la comparaba con
la media europea sin información de equipos.

Ahora se ajusta por temporada, solo con partidos anteriores al primero evaluado. Son 1.311
partidos de tres temporadas. Diferencia de pérdida logarítmica media en más de 3,5, 4,5 y 5,5;
negativo es mejor:

| Comparación | 24/25 | 25/26 | 26/27 | Conjunto [IC 95 %] |
|---|---:|---:|---:|---|
| Mezcla desplegada − fórmula fija anterior | −0,0018 | −0,0103 | −0,0127 | −0,0073 [−0,0126, −0,0018] |
| **Mezcla desplegada − media europea** | −0,0003 | −0,0052 | −0,0121 | **−0,0045 [−0,0082, −0,0008]** |
| Solo perfil doméstico − media europea | +0,0042 | −0,0031 | −0,0136 | −0,0021 [−0,0075, +0,0034] |

Criterio: ganar a la media europea en 3 de 3 temporadas, con el intervalo por debajo de cero.
**Se cumple.** Con la fuga, la segunda fila daba −0,0046: el fallo era real, pero no cambiaba la
conclusión. Parte de la mejora original (−0,0028 de −0,0073) venía solo de actualizar la media.

No incluye el ajuste por árbitro, que se desplegó aparte. En 2024/25 la ventaja es casi nula.

## 2. Rasgos nuevos para los eventos (rondas 7 y 8)

Cinco temporadas, de 2021/22 a 2025/26, contra una réplica simplificada del modelo de eventos.
Temporadas que mejoran, por pequeño que sea el cambio en la ronda 8 y en más de 0,0001 en la 7:

| Rasgo | Córners | Tiros | A puerta | Amarillas | Faltas |
|---|---:|---:|---:|---:|---:|
| Ritmo en casa y fuera por separado (7b) | 1/5 | 2/5 | 3/5 | 1/5 | 1/5 |
| Partidos en los últimos 14 días (7) | 1/5 | 1/5 | 3/5 | 1/5 | 0/5 |
| xG reciente (8) | 3/5 | 3/5 | 3/5 | — | — |
| Tiros para predecir tiros a puerta (8) | — | — | 3/5 | — | — |
| Valor de plantilla (8) | 3/5 | 4/5 | 1/5 | 4/5 | **5/5** |

En tiros y amarillas, el valor de plantilla llega a 4/5, pero ninguna temporada cambia más de
0,0003. No se sigue.

**Faltas.** El modelo desplegado ya lleva el nivel de faltas de cada liga y la réplica no. Como la
Premier, la liga más cara, es de las que menos faltas comete, el valor podía estar sustituyendo a la
liga. Se midió por encima de ese nivel, con 8.523 partidos:

| Rasgo añadido | Conjunto [IC 95 %] | Temporadas | 2026/27, no vista (596 partidos) |
|---|---|---:|---|
| Valor, sin nivel de liga | −0,00093 [−0,00119, −0,00066] | 5/5 | +0,00007 [−0,00086, +0,00107] |
| Nivel de liga, ya desplegado | −0,00194 [−0,00266, −0,00121] | 5/5 | −0,00236 [−0,00527, +0,00051] |
| **Valor, sobre el nivel de liga** | −0,00040 [−0,00056, −0,00023] | 5/5 | +0,00011 [−0,00012, +0,00036] |

Más de la mitad del efecto era la liga. Lo que queda no mejora en 2026/27, y el criterio lo exigía:
**rechazado**. Esa temporada se mide sin los goles esperados, que terminan en 2025/26, y su
intervalo incluye el cero: no demuestra que empeore.

## 3. Recalibrar con 2026/27

| Cambio | RPS en 2026/27 | Partidos |
|---|---:|---:|
| Gamma, rho y temper reajustados con 2020/21–2025/26 | +0,00011 | 331 |
| Reajuste cada mes | +0,00012 | 331 |
| Nivel de goles más rápido (K de 70 a 10, elegido en los mismos datos) | −0,00010 | 572 |

Negativo es mejor. **Los valores desplegados se quedan.** Gamma 1,60 habría dado −0,00102 en 2026/27,
pero ese valor solo se elige mirando el resultado. El motor sigue quedándose corto en goles: 2,82
previstos contra 3,03 reales con K = 70.

## 4. Estudios anteriores que se suben ahora

- **Datos de eventos** (`scripts/event_data/`): una sola temporada, 2017/18, y sin fuente en vivo.
  Repetido hoy con las mismas cifras: los pases al último tercio dan −0,0016 en 3 de 4 cortes.
- **Fuerza dinámica:** se conserva porque la propuesta de O5 cita sus cifras. Falta 2023/24.
- **Amarillas europeas, primera versión** (`scripts/experiment_euro_yellows.py`): tiene la misma
  fuga y solo evalúa 2026/27. La sustituye la del punto 1.

## Qué quedó fuera

- Las rondas 7 y 8 usan una réplica, no el modelo desplegado completo.
- El xG en córners está desplegado desde v0.73.0 con 4/5 temporadas. Aquí, contra la réplica de la
  ronda 8, da 3/5 y una media de +0,0001. La diferencia se investigó después
  ([ficha](2027-01-01-xg-corners.md)).

## Trampas encontradas

- **Un 0/5 que no medía nada.** La sección A de la ronda 7 se saltaba todas las temporadas y
  resumía «WINS: 0/5», igual que un resultado negativo. La 7b es la versión válida.
- **Por qué no saltó ninguna alarma.** La fuga daba cifras creíbles y un comentario en el guion la
  daba por buena: «usa todos los datos domésticos, lo cual está bien».
- **El árbitro no actúa en 2026/27.** En el guion europeo, los brazos con y sin árbitro dan
  exactamente lo mismo esa temporada: no hay árbitros cruzados para esos partidos.
