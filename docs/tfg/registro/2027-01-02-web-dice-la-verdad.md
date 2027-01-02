# Lo que la web decía del modelo y no era cierto

- **Fecha:** 2027-01-02
- **Tipo:** corrección
- **Capítulo de la memoria:** 8 y 10
- **Veredicto:** corregido

## El gráfico de la página de análisis

Decía que cuatro fuentes se apilan y que su suma es la lambda servida. Son cuatro estimaciones
completas de la misma lambda. Comprobado en los 8.662 partidos con las cuatro:

| | Goles esperados del local, de media |
|---|---|
| Lo que dibujaba el gráfico (la suma) | 6,36 |
| Lo que sirvió el motor | 1,53 |
| Goles reales | 1,53 |

Además, el motor desplegado usa solo dos de las cuatro: la de ocasiones (70 %) y la de goles
(30 %). Ahora se comparan esas dos, el pronóstico del motor y los goles reales, en medias de diez
partidos. Un test comprueba que la mezcla de las dos se parece a la lambda servida.

Las dos estimaciones llegan hasta 2024/25, porque salen de un experimento anterior. El pronóstico
del motor llega hasta 2025/26.

## Los textos

| Decía | Lo cierto |
|---|---|
| Las cuotas nunca son una entrada | El precio de un partido no entra en su pronóstico. Del mercado sí sale el nivel de goles de cada liga, con partidos ya jugados |
| Córners, tarjetas y jugadores salen de la misma distribución | Solo el resultado y los goles. Los demás tienen modelos propios |
| El modelo nunca pone a un goleador por encima del 35 % | 191 de 16.841 pronósticos lo superan; el máximo es 63,6 % |
| Elo calibrado con 20.000 partidos | 16.923 de liga y 1.000 europeos |
| Cada pronóstico del histórico se emitió antes del partido | Se reconstruyó después, usando solo datos anteriores a cada partido |
| Ajustado sobre 45.938 partidos | La cifra cambia a diario: «más de 46.000» |

El README repetía lo de las cuotas.

**Para la memoria:** si copiaste «las cuotas nunca son una entrada», corrígelo. Es la afirmación que
un tribunal comprobaría primero.
