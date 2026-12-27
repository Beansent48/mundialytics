# O5: pre-registro de los experimentos de mejora

- **Fecha:** 2026-12-26
- **Tipo:** experimento
- **Commits:** el que añade esta ficha es el pre-registro
- **Capítulo de la memoria:** 9
- **Veredicto:** en curso

## Contexto

Las propuestas y sus riesgos están en [`02-propuestas-o5.md`](../02-propuestas-o5.md).
Se eligieron las tres. **Este commit es anterior a cualquier resultado de A.** De B ya
se habían visto resultados parciales, y se declara abajo.

## Hipótesis u objetivo

- **A. Expulsiones.** Dar menos peso en el ajuste de ataque y defensa a los partidos con
  expulsión mejora el 1X2.
- **B. Fuerza dinámica.** Actualizar ataque y defensa tras cada jornada mejora el 1X2 del
  motor completo frente al ajuste semanal con decaimiento de 365 días.
- **C. Lesiones.** Una lista pública de lesionados mejora la predicción de la mañana.
  **No se ejecuta con Transfermarkt:** su `robots.txt` excluye a los agentes de IA, y con
  uno se iba a hacer la descarga; su licencia prohíbe los usos de IA. Queda pendiente de
  otra fuente.

## Criterio de éxito

A se acepta solo si se cumplen las cuatro condiciones:

1. diferencia media de RPS del 1X2 de −0,0005 o mejor;
2. mejora en al menos 5 de 6 temporadas;
3. intervalo al 95 % por debajo de cero (bootstrap por semanas, 10.000 remuestreos);
4. log loss del más/menos de 2,5 goles no más de 0,0005 peor.

B tiene dos fases:

- **Histórica, exploratoria.** Se calcula igual, pero no confirma nada: antes de este
  registro ya se conocían resultados favorables en cinco de esas temporadas.
- **Confirmatoria.** Partidos de las cinco ligas del 2026-12-28 al final de la
  temporada 2026/27, con la configuración congelada. Se acepta si la media mejora y el
  intervalo queda por debajo de cero. Si incluye el cero, es «no concluyente». Se calcula
  una vez, al acabar la liga, sea cual sea el resultado histórico.

## Datos y diseño

- 10.403 partidos, 2020/21 a 2025/26, prediciendo cada semana con lo anterior.
- **Línea base:** motor desplegado con valor de plantilla, sin nivel de goles de mercado
  ni señal de ausencias. El nivel de mercado no movió el 1X2 al desplegarlo.
- Solo cambia la capa de ataque y defensa, que pesa el 40 % de los goles esperados.
- **A:** peso del partido × minuto de la primera roja / 90, con máximo 1. Peso 1 si no hay
  roja en nuestros datos o no se conoce el minuto (menos del 2 % de las rojas por
  temporada). La forma reciente no se toca. Sin parámetros ajustados.
- **B:** paso y retroceso de temporada elegidos por log loss en 2017/18 a 2019/20, con una
  rejilla de ocho combinaciones. Los mismos partidos que la línea base; cada día se
  predice entero antes de aprender de él; un debutante hereda la media de los descendidos.
  **Configuración congelada: paso 0,02, sin retroceso** (log loss 0,97834 en 2017/18 a
  2019/20), fijada antes de puntuar ninguna temporada de evaluación.
- Guiones: `scripts/o5/refit_ad.py`, `scripts/o5/dynamic.py`, `scripts/o5/score.py`.

## Enmienda del 2026-12-26, antes de tener un resultado de A

- **Error de código en A.** La primera ejecución dio una diferencia de exactamente cero en
  los 10.403 partidos: el peso no llegaba al ajuste. No es un resultado y no se cuenta.
- **Causa: el motor desplegado no tiene decaimiento.** `ad_time_decay` vale `None`, y
  todos los partidos pasados pesan igual. Los «365 días» de este registro eran
  un supuesto falso; la línea base sí era la desplegada.
- **Corrección:** el peso de A es solo la fracción once contra once. Hipótesis y
  criterio no cambian. `score.py` ahora se detiene si un brazo es idéntico a la base.
- **B ya se había puntuado** en su fase histórica, que era exploratoria: −0,00078, 6/6.
- **Brazo nuevo, exploratorio:** ajuste semanal con vida media de 730 días, para saber si
  B gana por su estructura o solo por olvidar. 730 fue el mejor valor de un barrido
  anterior sobre estas mismas temporadas, lo que favorece a este brazo.

## Añadido a la fase confirmatoria (2026-12-26, antes del primer partido)

Además de B, que sigue siendo la hipótesis principal, se evaluará sobre los mismos
partidos y con el mismo criterio una **secundaria**: el ajuste semanal desplegado con vida
media de 730 días. Se propone tras ver su resultado histórico, así que ese resultado no la
confirma. La línea base es la misma, y se informará de las dos salgan como salgan.

## Resultado

En la [ficha de resultados](2026-12-26-o5-resultados.md).
