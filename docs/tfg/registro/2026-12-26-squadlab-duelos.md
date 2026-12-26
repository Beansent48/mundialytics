# SquadLab: cartas especiales, dificultad y duelos

- **Fecha:** 2026-12-26
- **Tipo:** componente
- **Commits:** `083ea92`
- **Capítulo de la memoria:** 6 (plataforma web)
- **Veredicto:** verificado en local

## Contexto

En SquadLab, coleccionar cartas no tenía un fin, con las mejores se ganaba con
facilidad y no se podía jugar contra nadie. Nada de esto forma parte de los
objetivos O1 a O6.

## Hipótesis u objetivo

Dar un motivo para seguir coleccionando, un modo más exigente y una forma de jugar
entre dos personas, sin que el navegador decida nada que puntúe.

## Datos y diseño

- **Cartas especiales (247):** 35 de Balón de Oro (1991 a 2026), 64 de máximo goleador, 63
  de máximo asistente, 26 de mejor portero y 59 de partidos con cuatro goles o más.
  Goles, asistencias y partidos salen de Understat, de 2014/15 a 2025/26. Los porteros son
  el Trofeo Zamora y el Guante de Oro de la Premier, transcritos a mano en
  `data/curated/award_winners.csv`.
- **Dificultad:** un tope de media de 82 (doble de XP) o de 79 (triple). Se exige al once y
  a la plantilla entera. Los topes salen de simular la Champions con plantillas al azar:

| Media | Llega a cuartos | Campeón |
|---|---|---|
| 79 | 5 % | 0 % |
| 82 | 32 % | 2 % |
| 85 | 65 % | 17 % |

- **Duelo:** una fila por duelo, con tres semillas que no salen del servidor: las cartas de
  cada jugador y el partido. Cada elección se comprueba contra la mano repartida. Del rival
  solo se envía cuántas cartas lleva. Si se acaba el tiempo, los huecos se llenan con la
  peor carta de cada mano.
- **Contra el abuso:** solo dan XP los tres primeros duelos del día, y solo a quien ha
  elegido al menos 11 cartas.

Código: `scripts/build_squadlab_special_cards.py`, `api/squadlab.py`, `web/lib/duels.ts`,
`web/lib/duels-data.ts`, `web/lib/gamification.ts`. Migración `0007`.

## Resultado

- Tests de la web: 46 pasados, 0 saltados, con PGlite en lugar de Postgres y un doble de la
  API de modelos. Seis lecturas simultáneas de un duelo terminado lo pagan una sola vez.
- Suite de Python: 869 pasados, 3 saltados.
- En el navegador, con la API real: un duelo entero entre dos cuentas y una partida en
  «leyenda», con el tope bloqueando el botón. En 375 px y en 1024 px.

## Qué quedó fuera

- Cartas de mejor jugador de la temporada: no hay una fuente en el repositorio.
- Las asistencias son las que cuenta Understat y pueden no coincidir con el premio oficial.
- La pila de Docker.

## Trampas encontradas

- Con las mismas cartas para los dos, ambos elegían el mismo equipo y el duelo era una
  moneda al aire. Cada jugador recibe las suyas.
- El Sandbox solo ofrecía las mejores cartas: la peor de medio tenía 85, así que con un tope
  de 82 o de 79 no se podía montar un equipo. Se vio al jugarlo, no en los tests.
- Al reabrir una partida guardada se perdía la dificultad.
- PGlite atiende a todas las conexiones con una sola sesión y mezcla sus consultas («bind
  message supplies…»). Con una única conexión no ocurre, y en la CI, con Postgres, tampoco.
