# Partidos sin temporada, y la web caída mientras se reajusta

- **Fecha:** 2027-01-02
- **Tipo:** corrección
- **Capítulo de la memoria:** 6, 8 y 10
- **Veredicto:** corregido y desplegado en local el mismo día

## Qué pasó

El 2 de enero, tras el refresco de las 10:00, la API local respondió «modelo cargando» durante seis
minutos y volvió sin el modelo de jugadores. Son tres defectos encadenados.

1. **Temporada perdida.** El descargador de ESPN solo ponía la temporada al crear el fichero. Cada
   partido añadido después quedaba sin ella: 22.001 de 32.789 filas de liga y 7.897 de 14.247 de
   Europa. Está así desde el 4 de septiembre de 2026.
2. **Un fallo guardado como si fuera un modelo.** Con tantas filas vacías, pandas 3.0.3 falla al leer
   esa columna sola. Con los datos hasta el 30 de diciembre aún la leía. La API se quedó sin modelo
   de jugadores y guardó ese vacío en disco, así que reiniciarla no lo habría arreglado.
3. **La web esperaba al modelo nuevo.** Mientras se ajustaba, todas las páginas recibían un error.

## A qué afectó

- **A los pronósticos, no.** El estado de cada jugador se filtra por fecha, no por temporada.
- **A las plantillas, sí.** Tomaban esas filas por temporadas viejas y las descartaban. SquadLab usa esos
  recuentos en las cartas, así que algunas cambiarán en el primer refresco con el arreglo.
- **A la nube, poco todavía.** Allí faltaban 440 filas, pero habría acabado igual.

| Liga 2026/27 | Partidos antes | Partidos ahora | Goles antes | Goles ahora |
|---|---|---|---|---|
| Haaland | 5 | 18 | 5 | 16 |
| Mbappé | 7 | 18 | 7 | 17 |
| Todas las apariciones del fichero | 7.868 | 23.955 | 734 | 2.265 |
| Europa, todas las apariciones | 4.526 | 10.128 | 481 | 1.020 |

El último partido de liga que contaban las plantillas era del 20 de septiembre de 2026.

## Por qué justo ese día

Con las 18 columnas del fichero, pandas 3.0.3 lo lee en bloques de 32.768 filas. Falla al pedir solo la
temporada si un bloque posterior no tiene ninguna. Comprobado recortando el fichero real: con 32.768 filas
lee bien y con 32.769 falla. El refresco del 2 de enero lo dejó en 32.789.

## El arreglo

- La temporada sale de la fecha de cada partido. Los ficheros viejos se completan solos.
- Un modelo de jugadores que falla no se guarda en disco ni sustituye a uno que funciona.
- Mientras se ajusta el modelo nuevo, responde el anterior. Si el ajuste falla, sigue el anterior y se
  reintenta a los cinco minutos.

Comprobado con el fichero real: se lee la columna y el modelo de jugadores se ajusta con las 32.789
filas. El cambio de un modelo a otro está probado con tests y, tras
desplegarlo, con la API en marcha: ajustó los modelos nuevos durante 85 segundos y las 90 peticiones
válidas de ese rato respondieron bien, la más lenta en 0,4 segundos.

La lectura por bloques tiene su propia prueba. Las cuatro primeras no la cubrían: seguían pasando al quitar
ese arreglo.

## Lo que enseña

El aviso estaba escrito cada mañana en el registro: «ignoro 22.001 filas de temporadas anteriores». Era
una protección añadida en octubre contra otro error, y tapó este.

**Una carrera en el propio arreglo.** La recarga en segundo plano podía lanzarse dos veces si una
visita llegaba justo al terminar la primera. Los datos eran correctos, pero se repetía el ajuste. Lo
destapó un test que falló por azar en la integración continua, en otro PR. Ahora hay dos tests que
reproducen la carrera sin depender del azar.
