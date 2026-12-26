# SquadLab: cartas especiales, modificadores y duelos

- **Fecha:** 2026-12-26
- **Tipo:** componente
- **Commits:** `083ea92`, `48abe9e`, `8ef60ec`, `8654f4c`, `187c488`, `e8a0960`, `1e7d26a`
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

- **Cartas especiales (239):** 35 de Balón de Oro (1991 a 2026) con 100 de media; 55
  europeas con 99 (32 Botas de Oro desde 1996/97, 16 máximos asistentes y 7 trofeos Yashin);
  125 de liga con 95 (52 goleadores, 47 asistentes y 26 porteros) y 24 actuaciones históricas.
  Quien ganó el premio europeo no tiene además el de su liga por la misma temporada. Los
  goles de las Botas de Oro desde 2014/15 se contrastan con Understat al generar las cartas.
  El máximo asistente de Europa no es un trofeo oficial: sale de las cinco grandes ligas.
  Goles y asistencias salen de Understat, de 2014/15 a 2025/26. Los porteros son
  el Trofeo Zamora y el Guante de Oro de la Premier, transcritos a mano en
  `data/curated/award_winners.csv`.
- **Ficha de los premios:** cada carta enseña las cifras de su temporada.
  - Desde 2014/15 salen de Understat, solo liga, calculadas partido a partido en
    `scripts/special_card_facts.py`. De la Bundesliga 2024/25 solo hay totales de temporada.
  - Las anteriores, y todas las de los Balones de Oro, se leyeron en las tablas de carrera de
    Wikipedia y están en `data/curated/award_seasons.csv`. Faltan los partidos de Nedvěd en
    2002/03, porque los parciales de su tabla no suman el total, y los goles de Machlas fuera
    de la liga.
  - Los 90 textos de Balón de Oro, Bota de Oro, asistente de Europa y Yashin están escritos a
    mano, en español y en inglés. Los de liga se componen con los datos: ventaja sobre el
    segundo, tripletes, rachas o socio preferido.
  - La generación falla si los goles, las asistencias o las porterías a cero de un premio no
    coinciden con Understat, y un test exige todos los textos en los dos idiomas.
- **Actuaciones históricas (24):** elegidas a mano en `data/curated/memorable_performances.csv`:
  4 porteros, 6 defensas, 6 centrocampistas y 8 delanteros, de 1986 a 2022, todas con 97.
  Sustituyen a 59 cartas de partidos con cuatro goles o más, que solo premiaban a
  goleadores e incluían partidos que casi nadie recuerda. Es una selección editorial, no
  una medida. Los datos que las fuentes discuten se dejaron fuera del texto, como el número
  de asistencias de Xavi en el 2-6.
  Tienen diseño propio (un partido de noche y la cifra por la que se recuerda cada una) y su
  ficha cuenta el momento, en español y en inglés. Un test exige todos los textos.
- **Diseño de las cartas:** un solo rasgo por tipo y un destello al repartir una buena, con
  rayos en las más raras. En un draft de prueba de 85 cartas brillaron 9 y 2 llevaron rayos.
  La animación respeta la opción del sistema de reducir el movimiento.
- **Rareza:** dentro de cada tipo, unas cartas pesan más que otras en el sorteo. Con 90
  cartas por draft, de media sale un premio de liga cada 3 o 4 drafts, una actuación
  histórica cada 11, un premio europeo cada 18 y un Balón de Oro cada 47.
- **Modificadores:** reglas que se eligen a cambio de más XP. Sustituyen a una primera
  versión con tres niveles de dificultad. Cada bonus se fijó simulando 45 drafts por regla,
  con el mejor equipo permitido y tres Champions cada uno (135 partidas por fila):

| Regla | Media del once | XP medio | Campeón | Bonus |
|---|---|---|---|---|
| Ninguna | 84,9 | 203 | 24 % | |
| Sin iconos | 83,9 | 166 | 13 % | 25 % |
| Uno por club | 83,8 | 170 | 14 % | 25 % |
| Banquillo de 70 como mucho | 84,9 | 145 | 7 % | 40 % |
| Media máxima de 82 | 81,7 | 127 | 0 % | 75 % |
| Ninguna carta por encima de 88 | 79,8 | 103 | 1 % | 100 % |
| Media máxima de 79 | 78,7 | 94 | 1 % | 150 % |
| Solo cartas actuales | 78,8 | 93 | 0 % | 150 % |

  Las cuatro últimas limitan lo mismo, así que solo se puede elegir una. El bonus se acerca
  a lo que cada regla quita; no es una compensación exacta. «Uno por club» y «banquillo» se
  simularon con una elección sencilla, no con la óptima, así que su efecto real es algo menor.
- **Reto diario:** dos modificadores al día, sacados de la fecha y comprobados con las cartas
  de ese día: solo se ofrece una pareja si existe un equipo que la cumple. En 90 días salieron
  11 parejas distintas y ningún día sin reglas. Clasificación pública de hoy y de ayer, solo
  con el apodo que cada persona elija, y 10 XP más por día seguido, hasta 70.
- **Duelo:** una fila por duelo, con tres semillas que no salen del servidor: las cartas de
  cada jugador y el partido. Cada elección se comprueba contra la mano repartida. Del rival
  solo se envía cuántas cartas lleva. Si se acaba el tiempo, los huecos se llenan con la
  peor carta de cada mano.
- **Contra el abuso:** solo dan XP los tres primeros duelos del día, y solo a quien ha
  elegido al menos 11 cartas.

Código: `scripts/build_squadlab_special_cards.py`, `api/squadlab.py`, `web/lib/duels.ts`,
`web/lib/duels-data.ts`, `web/lib/modifiers.ts`, `web/lib/challenge-data.ts`. Migración `0007`.

## Resultado

- Tests de la web: 51 pasados, 0 saltados, con PGlite en lugar de Postgres y un doble de la
  API de modelos. Seis lecturas simultáneas de un duelo terminado lo pagan una sola vez.
- Suite de Python: 872 pasados, 3 saltados.
- Pila de Docker completa, con Postgres real y la base local ya existente: las migraciones
  0005 a 0007 se aplicaron sin perder cuentas ni partidas. Tres envíos simultáneos del reto
  guardan uno solo, y un duelo entre dos cuentas termina y paga a ambas.
- En el navegador, con la API real: un duelo entero entre dos cuentas y un reto
  diario entero con sus dos reglas, hasta salir en la clasificación. En 375 px y en escritorio.

## Qué quedó fuera

- Cartas de mejor jugador de la temporada: no hay una fuente en el repositorio.
- Las asistencias son las que cuenta Understat y pueden no coincidir con el premio oficial.

## Trampas encontradas

- Con las mismas cartas para los dos, ambos elegían el mismo equipo y el duelo era una
  moneda al aire. Cada jugador recibe las suyas.
- El Sandbox solo ofrecía las mejores cartas: la peor de medio tenía 85, así que con un tope
  de 82 o de 79 no se podía montar un equipo. Se vio al jugarlo, no en los tests.
- Con la media ya resuelta, en el Sandbox seguía siendo imposible un banquillo de 70.
- El catálogo escribía algunos clubes de dos formas («Man City» y «Manchester City»), y eso
  permitía saltarse «uno por club».
- PGlite atiende a todas las conexiones con una sola sesión y mezcla sus consultas («bind
  message supplies…»). Con una única conexión no ocurre, y en la CI, con Postgres, tampoco.
