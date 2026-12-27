# Nivel propio para los tiros y córners europeos

- **Fecha:** 2026-12-28
- **Tipo:** experimento
- **Capítulo de la memoria:** 9
- **Veredicto:** pendiente (criterio fijado antes de ejecutar)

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
