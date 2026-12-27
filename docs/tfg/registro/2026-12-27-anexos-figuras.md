# Anexos B y G, y figuras de la evaluación en vivo

- **Fecha:** 2026-12-27
- **Tipo:** componente
- **Commits:** `6609ce6`
- **Capítulo de la memoria:** 7, 8 y anexos
- **Veredicto:** material listo

## Objetivo

Dejar generado lo que la estructura marcaba como *(generar)* y no dependía de ti:
[anexo B](../anexos/B-fuentes.md), [anexo G](../anexos/G-experimentos.md) y las
figuras del capítulo 8.

## Datos y diseño

`scripts/tfg/figures.py` dibuja y guarda en `scripts/tfg/figures.json` todas las cifras.
Todo es fuera de muestra: pronósticos registrados antes de cada partido, hasta el
27 de diciembre de 2026. Los intervalos son del 95 % (Wilson en la calibración,
*bootstrap* en el RPS).

## Resultado

| Grupo | Partidos | RPS | IC 95 % | Tasas base |
|---|---:|---:|---|---:|
| Hasta v0.62 | 177 | 0.2006 | [0.1832, 0.2188] | 0.2296 |
| v0.63: nivel de goles y afilado | 214 | 0.2060 | [0.1884, 0.2243] | 0.2332 |
| v0.75: peso del xG 0.70 | 105 | 0.2032 | [0.1807, 0.2264] | 0.2339 |
| Todas las ligas | 496 | 0.2035 | [0.1925, 0.2150] | 0.2323 |
| Europa (otro motor) | 288 | 0.1959 | [0.1766, 0.2162] | 0.2362 |

![RPS en vivo](../figuras/tfg-2-rps-en-vivo.png)

El backtest (0.1993) cae dentro del intervalo de todos los grupos, y todos quedan por
debajo de sus tasas base. **Los intervalos de los tres despliegues se solapan casi
por completo: con esta muestra no se puede decir cuál es mejor**, y sus partidos no
son los mismos.

![Calibración](../figuras/tfg-1-calibracion-en-vivo.png)

Error de calibración con 10 tramos: 0.0147 en el 1X2 (784 partidos) y 0.0365 en más de
2,5 goles (994). En goles, el tramo del 40 al 60 % publica menos de lo que ocurre, el
mismo sesgo que ya motivó el nivel de goles externo. Dos tramos con menos de 20
casos no se dibujan, pero están en el JSON y cuentan en el error.

## Qué quedó fuera

- Los 210 partidos anteriores a la trazabilidad no tienen las tres probabilidades y
  no entran en el 1X2; en goles sí, y por eso son 994.
- El ECE depende de los tramos: con 5, como en la ficha del 11 de noviembre, da 0.0128.
  Di siempre cuántos usas.
