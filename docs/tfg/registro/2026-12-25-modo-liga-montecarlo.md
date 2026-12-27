# Modo liga y Monte Carlo de SquadLab: roto uno, demasiado lento el otro

- **Fecha:** 2026-12-25
- **Tipo:** corrección
- **Commits:** `0af4d67`
- **Capítulo de la memoria:** 6 (industrialización, catálogo de defectos)
- **Veredicto:** verificado en local; sin probar en la pila de Docker

## Contexto

El Monte Carlo de SquadLab pedía 200 torneos en una sola petición. La auditoría
midió entre 9 y 27 s para 50, y el proxy de Next corta a los 30 s. Al medir también
el modo liga apareció que ninguna de sus peticiones podía funcionar.

## Hipótesis u objetivo

Que las dos simulaciones respondan antes del corte del proxy, sin cambiar sus
resultados, y que las cinco ligas se puedan jugar.

## Criterio de éxito

Escrito durante el trabajo, no antes: mismo resultado para la misma semilla, y las
cinco ligas completas con 20 o 18 equipos.

## Resultado

**Modo liga.** Tres defectos, desde que se publicó en `1404e03`:

| Defecto | Efecto |
|---|---|
| Leía `team_competition_`, un atributo que el motor nunca tuvo | lista de equipos, temporada y Monte Carlo fallaban siempre |
| Llamaba «La Liga» a lo que los datos llaman «LaLiga» | LaLiga no habría encontrado equipos; su catálogo de draft se quedaba en 6 cartas por puesto en vez de 40 |
| El reparto filtraba por el identificador de la web, no por el nombre de la liga | 60 de 60 cartas eran leyendas; ahora 57 de 60 son jugadores actuales (Premier League) |

El tercero no daba error. También se corrige el descenso en ligas de 18 equipos,
que usaba los puestos de una de 20.

**Tiempo.** Una temporada pasa de 98 s (con el perfilador activo) a entre 6 y 7 s:
calculaba tiros, córners, faltas y tarjetas de 342 partidos entre clubes reales y
los descartaba. Los goles esperados son idénticos en 30 de 30 partidos comparados.
No se ha tocado el código del motor, así que su huella no cambia.

**Monte Carlo.** El equipo rival se reconstruía en cada torneo; ahora se reutiliza.
Con 30 torneos, 8,5 s a 6,0 s y resultado idéntico byte a byte. Además hay un
presupuesto de 12 s: al agotarse devuelve los torneos jugados y dice cuántos son,
con un mínimo de 20. Solo se ejecuta uno a la vez; el siguiente espera 10 s y
recibe un 429.

**Por HTTP, con el servidor ya precargado:** liga en 6,0 s; Monte Carlo de Champions,
62 torneos en 14,2 s; Monte Carlo de LaLiga, 27 temporadas en 14,7 s. La precarga de
SquadLab tarda 37 s en segundo plano tras arrancar, después de la de los partidos.

Suite completa: 849 tests pasados, 3 saltados. Tras añadir la precarga se repitieron
los 21 ficheros que tocan la API o SquadLab: 251 pasados, 1 saltado.

## Qué quedó fuera

- **Precisión.** Con 20 a 60 simulaciones, una probabilidad cercana al 50 % lleva un
  error típico de entre 6 y 11 puntos. La pantalla muestra cuántas se jugaron, no
  ese margen.
- Llevar la simulación a un proceso aparte, que permitiría volver a las 200.

## Trampas encontradas

- El modo liga se publicó sin un solo test. La web atrapaba el error y mostraba un
  mensaje genérico, así que nadie vio el motivo.
