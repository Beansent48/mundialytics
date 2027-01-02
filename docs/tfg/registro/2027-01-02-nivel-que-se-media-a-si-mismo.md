# El nivel de goles que se medía a sí mismo

- **Fecha:** 2027-01-02
- **Tipo:** incidente · corrección · experimento
- **Commits:** `809c4c8` (criterio, antes de ejecutar), `86c5614` (arreglo)
- **Capítulo de la memoria:** 7 (explotación), con el experimento en el 8
- **Veredicto:** cumple el criterio; desplegado en local el mismo día, falta verlo en la nube

## Contexto

Desde el 2026-10-17 el motor multiplica los goles esperados de cada liga por un nivel que
saca del mercado: cuánto habría que subir nuestros goles para dar el precio que da la casa
a más/menos de 2,5, en partidos ya jugados. Salió al revisar los avisos de la ejecución
diaria: la nube y la web local imprimían niveles distintos para la misma liga.

Había dos defectos, que en la nube se compensaban en parte:

1. **Realimentación.** El nivel se validó sobre pronósticos sin corregir. En producción se
   leían del registro, que ya lleva la corrección. Una liga corregida un 5 % parece casi
   bien, y el nivel siguiente sale más bajo.
2. **Reconstrucción sin datos del curso.** El 2026-11-24 la nube perdió su caché y rehízo
   los 548 partidos de la temporada con un 0 % de goles esperados del curso actual. Ese
   fichero mandaba sobre los pronósticos realmente emitidos y no volvió a calcularse.

## Hipótesis u objetivo

Medir el nivel sobre el pronóstico sin corregir recupera la mejora que se validó.

## Criterio de éxito

Escrito en `scripts/market_level/score_feedback.py` y guardado en git antes de ejecutar la
variante desplegada (la otra ya se conocía): mejorar de media la pérdida logarítmica de
más/menos 2,5 en las seis temporadas cerradas y en al menos 4 de 6, sin empeorar el RPS
del 1X2 más de 0,0001.

## Datos y diseño

10.401 partidos de 2020/21 a 2025/26, pronosticados semana a semana. K=70, mismo recorte y
solo fechas anteriores a cada partido. 2026/27 (297 partidos) se informa aparte y no decide.

## Resultado

| Comparación | Más/menos 2,5 (pérdida log.) | Temporadas que mejoran | RPS 1X2 |
|---|---|---|---|
| Sin realimentar − sin nivel | −0,000614 ± 0,000248 | 5/6 | −0,000000 |
| Como estaba desplegado − sin nivel | −0,000473 ± 0,000164 | 5/6 | −0,000002 |
| **Sin realimentar − como estaba** | **−0,000141 ± 0,000093** | **5/6** | +0,000001 |

En 2026/27 la última comparación da −0,000922. La temporada que empeora es 2024/25.

Nivel por liga con los datos del 2027-01-02:

| Liga | Web local | Nube | Corregido |
|---|---|---|---|
| Bundesliga | 1,0206 | 1,0318 | 1,0311 |
| LaLiga | 1,0610 | 1,0934 | 1,0846 |
| Ligue 1 | 1,0431 | 1,0459 | 1,0586 |
| Premier League | 1,0384 | 1,0549 | 1,0576 |
| Serie A | 1,0508 | 1,0904 | 1,0718 |

## Veredicto

Cumple. La mejora es pequeña: 1,5 errores típicos, así que por sí sola no es concluyente. Se
adopta porque devuelve al modelo lo que se validó, y porque la web y el registro vuelven a
dar el mismo pronóstico.

- Cada fila del registro guarda el nivel aplicado (`mkt_level`) y se descuenta al medir.
- Los 831 partidos registrados hasta hoy quedan sin corregir en
  `data/curated/season_lambdas_2026_2027.csv`. En 241 se usó el nivel que la nube imprimió
  en su ejecución; en 162, la repetición del cálculo de entonces.
- La reconstrucción solo rellena huecos: ya no manda sobre lo emitido.

El registro de pronósticos no se toca: lo emitido queda como se emitió.

## Qué quedó fuera

- La comparación en vivo entre nube y web local: son niveles distintos en pocos partidos.
- `scripts/experiment_market_level_k.py` leía pronósticos ya corregidos y comparaba valores
  de K sobre ellos. Su conclusión (mantener K=70) no se ha repetido.

## Trampas encontradas

- **Una corrección que se mide sobre su propia salida se debilita sin dar error.** El código
  ya avisaba de que «solo puede debilitarse en silencio», pero vigilaba el número de
  partidos, no el valor.
- **Una copia de seguridad que se regenera sola puede quedar peor que el hueco que tapa.**
- Dos sistemas que deben dar lo mismo y nadie compara acaban separándose.
