# Nivel propio para los tiros y córners europeos

- **Fecha:** 2026-12-28
- **Tipo:** experimento
- **Commits:** `bbf8264` (criterio)
- **Capítulo de la memoria:** 9
- **Veredicto:** candidato en tiros a puerta; rechazado en tiros y córners. Nada desplegado

## Hipótesis

Los tiros, tiros a puerta y córners de Europa salen de una fórmula con el Elo ajustada solo
con las cinco grandes ligas. En 2026/27 se queda corta en tiros y se pasa en córners
([detalle](2026-12-28-evaluacion-europa.md)). Si el desajuste es estable, bastará con
multiplicar el recuento esperado por un factor por mercado, medido en temporadas europeas
anteriores. No cambia nada más.

## Datos

- Cuatro temporadas europeas, de 2022/23 a 2025/26, con los recuentos de ESPN y el Elo previo
  al partido. Solo entran los partidos con el Elo de los dos equipos en disco.
- 2026/27: lo publicado de verdad, ya evaluado.
- El análisis principal llega hasta enero, cuando no hay prórrogas. Con las eliminatorias se
  repite como comprobación, sin que decida.

## Criterio, por mercado

Cada temporada de prueba (2023/24, 2024/25 y 2025/26) usa el factor de las anteriores. Se mide
la pérdida logarítmica media en las líneas publicadas, candidato menos desplegado. El mercado
queda como candidato si cumple las tres:

1. En las tres temporadas juntas mejora, con el intervalo del 95 % entero por debajo de cero.
2. Mejora en al menos dos de las tres, y en ninguna empeora más de 0,002.
3. En 2026/27 no empeora, y lo publicado en la línea central se acerca a lo ocurrido.

## Límites conocidos de antemano

- La hipótesis nace de mirar 2026/27, así que la condición 3 no es una prueba independiente.
  Las que deciden son la 1 y la 2, con temporadas que no se han mirado.
- La fórmula desplegada se ajustó con ligas hasta 2025/26, lo que favorece al modelo desplegado.
- Son tres mercados a la vez, y uno podría pasar por azar.
- Aunque pase, no se despliega sin la decisión del autor.

## Resultado

Hay Elo de los dos equipos en 1.232 de 1.876 partidos (66 %). Cambio de la pérdida
logarítmica; negativo es mejor:

| Mercado | 23/24 | 24/25 | 25/26 | Las tres [IC 95 %] | 2026/27 | Condiciones |
|---|---:|---:|---:|---|---:|---|
| Tiros a puerta | −0,0048 | −0,0084 | −0,0079 | **−0,0073 [−0,0125, −0,0020]** | −0,0223 | 1, 2 y 3 |
| Tiros | −0,0046 | −0,0007 | −0,0081 | −0,0041 [−0,0112, +0,0031] | −0,0531 | 2 y 3; falla la 1 |
| Córners | +0,0135 | +0,0021 | −0,0087 | +0,0020 [−0,0085, +0,0126] | −0,0112 | 3; fallan 1 y 2 |

Con las eliminatorias, el signo de las tres columnas conjuntas y los veredictos no cambian.

## Qué se concluye

- **Tiros a puerta: candidato.** Con el factor 1,052, «más de 8,5» pasaría en 2026/27 de
  54,1 % a 59,5 %. Ocurre un 66,5 %: corrige menos de la mitad del desajuste.
- **Tiros: rechazado con esta prueba.** El factor de temporadas anteriores (1,041) apenas toca
  el problema: «más de 24,5» pasaría de 51,5 % a 58,2 % y ocurre un 76,9 %. Lo grueso es un
  salto de 2026/27, igual que en los
  [tiros de jugador](2026-12-27-diagnostico-tiros-jugador.md) de las ligas.
- **Córners: rechazado.** El factor medido en una temporada no sirve para la siguiente.

## Qué quedó fuera

- El 34 % de partidos sin Elo en disco, sobre todo de clubes de fuera de las grandes ligas.
- Un nivel que se actualice durante la temporada. Sería otra hipótesis, con su propio criterio
  y con partidos aún no jugados: 2026/27 ya se ha mirado.

## Cómo reproducirlo

`python scripts/euro_events/experiment.py` (20 segundos; escribe `experiment.json`).
