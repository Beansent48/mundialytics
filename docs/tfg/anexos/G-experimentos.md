# Anexo G. Registro histórico de experimentos

Material para la memoria, no redacción. Cada cifra está copiada del commit o de la
versión que se cita (`git show <commit>`); no se ha vuelto a ejecutar nada.

**Cómo leerlo.** En RPS y log loss, menos es mejor: un signo negativo es una mejora.
«5/6» son temporadas que mejoran sobre temporadas probadas. **No compares cifras
absolutas entre filas**: cambian la muestra, el reajuste y la línea base.

## 1. Antes del TFG (hasta el 20 de octubre de 2026)

Son antecedentes: sostienen la discusión, no se reclaman como aportación.

### Motor de partido (resultado y goles)

| Fecha | Idea | Resultado | Veredicto | Origen |
|---|---|---|---|---|
| 29-06 | Elo como variable del modelo de goles | RPS 0,2112 → 0,2033, una temporada | Desplegado | `8c06142` |
| 21-07 | Más peso a la capa ataque-defensa (60 % → 30 % del modelo de goles) | RPS −0,0022, 8/8 | Desplegado | `2e1d0ab` |
| 21-07 | xG como variable, como objetivo o dentro del Elo | Marginal: ya lo recoge ataque-defensa | Rechazado | `2e1d0ab` |
| 22-07 | Predictor propio de tasa de xG con la forma al día | RPS 0,2066 → 0,2027, 5/5 | **Desplegado; la mayor mejora** | `fbbe0fb` |
| 22-07 | Forma separada en casa y fuera, y efecto sin público | RPS +0,0006 | Rechazado | `333767e` |
| 22-07 | Jugada abierta y balón parado por separado | RPS −0,00010, 4/6; goles peor | Rechazado | `74d2573` |
| 22-07 | Forma con más peso a lo reciente (EWMA) | RPS 0,2015 → 0,2012, 6/6 | Desplegado | `0ff334e` |
| 22-07 | Modelo de xG propio | RPS +0,0029, 0/5 | Rechazado | `0ff334e` |
| 22-07 | Árboles (GBT) sobre los componentes | RPS +0,0044 | Rechazado | `0ff334e` |
| 22-07 | Forma ajustada por rival | RPS +0,0006 | Rechazado | `0ff334e` |
| 23-07 | Colas de goles más finas que Poisson | Log loss O/U 2,5 −0,0012, 5/5 | Desplegado después (14-09) | `64aa891` |
| 23-07 | Calibración vectorial del 1X2 | RPS +0,0005, 2/5 | Rechazado | `64aa891` |
| 23-07 | Motor doméstico en partidos europeos | 0,2242 frente a 0,2129 del Elo, 263 partidos | Rechazado | `e57e89e` |
| 04-09 | Encoger cada competición hacia la media (selecciones) | 1 mejor, 2 peores, 2 iguales de 5 | Rechazado | `15a21c2` |
| 29-09 | Valor de mercado de la plantilla | RPS 0,2006 → 0,1999, 5/6 | Desplegado | v0.54.0 |
| 29-09 | Penalizar a los recién ascendidos | RPS +0,0003 | Rechazado | v0.54.0 |
| 29-09 | Habituales ausentes del once, una hora antes | RPS 0,1995 → 0,1989, 6/6 | Desplegado | v0.55.0 |
| 29-09 | Descanso, Champions, entrenador nuevo, motivación | Como mucho 4/6 o cerca de cero | Rechazado | v0.55.0 |
| 05-10 | Partidos europeos en la forma | RPS +0,00000; O/U 2,5 +0,00054 | Rechazado | `fe91b82` |
| 06-10 | Tiros para mover el total de goles | O/U 2,5 de +0,00025 a +0,00035 | Rechazado | `fda070f` |
| 17-10 | Nivel de goles corregido con nuestros residuos | 1/6 temporadas históricas | Rechazado | `69fb73c` |
| 17-10 | Olvidar la forma de hace más de dos años | RPS +0,00012, 3/6 | Rechazado | `4e2e71b` |
| 17-10 | Nivel de goles implícito en Bet365 | O/U 2,5 −0,00047 (t −1,90), 5/6 | Desplegado | `scripts/market_level/` |
| 18-10 | Dependencia entre goles (Poisson bivariante y cópulas) | Ningún pronóstico llega a 5/6 | Rechazado | `ee60bc1` |
| 18-10 | Afilar solo el contraste local-visitante | RPS −0,00015 y log loss −0,00128, 6/6 | Desplegado | v0.63.0 |

### Pronósticos de eventos y de jugador

| Fecha | Idea | Resultado | Veredicto | Origen |
|---|---|---|---|---|
| 22-07 | Tiros y xG para los córners | Sin ganancia, o peor | Rechazado | `1b9c4e9` |
| 22-07 | Superioridad esperada entre equipos | Mejora los cinco eventos, ~5/5 | Desplegado | `c7c933f` |
| 22-07 | Minutos de jugador en dos modos | Idéntico a 4 decimales | Rechazado | `c7c933f` |
| 23-07 | Lo que se juega cada equipo, en tarjetas y faltas | 5/5 | Desplegado | `26e125f` |
| 29-09 | Nivel de la liga en la temporada, faltas | Log loss −0,0013, 5/5 | Desplegado | v0.56.0 |
| 29-09 | El mismo nivel para tiros | 2/5 | Rechazado | v0.56.0 |
| 29-09 | Árbitro en cuatro ligas más | 11 líneas, 3/3 | En el código, pero sin efecto en vivo: el árbitro no se conoce antes del partido | v0.56.0 |
| 29-09 | Estado del jugador con datos de esta temporada | Todos mejoran, 5/5 | Desplegado | v0.57.0 |
| 29-09 | Repartir lo esperado del equipo entre el once | −0,0002 en goles; tiros 0/5 | Rechazado; la primera pasada tenía fuga de datos | v0.57.0 |
| 17-10 | Estado antiguo en faltas y tarjetas | Faltas 3/6 (t −1,13); tarjetas 5/6 (t −0,73) | Rechazado | `310f041` |

### Diagnósticos

| Fecha | Pregunta | Respuesta | Origen |
|---|---|---|---|
| 26-08 | ¿De dónde sale la distancia a Bet365 en el 1X2? | De información, no de calibración: recalibrar cierra solo el 10 % | `5514f18` |
| 06-10 | ¿Y en más/menos 2,5 goles? | Captamos el 63 % de lo que sabe el cierre; sumarle nuestra cifra no aporta | `fda070f` |

## 2. Durante el TFG (desde el 20 de octubre de 2026)

| Fecha | Idea | Resultado | Veredicto | Origen |
|---|---|---|---|---|
| 19-11 a 25-11 | Dispersión por liga, memoria por evento y xG en córners | 4/5 o 5/5 según el caso | Desplegado (v0.69 a v0.74) | `2802abf` a `373757f` |
| 24-11 | Faltas esperadas como variable de las tarjetas | Validada en un guion aparte; en producción empeoraba 4 de 5 líneas | Desactivada el 04-12 | `5082553` |
| 28-11 | Peso de la tasa de xG de 0,60 a 0,70 | RPS −0,00046, 6/6, **elegido sobre esas mismas temporadas** | Desplegado | `271167f` |
| 26-12 | O5-A: menos peso a partidos con expulsión | RPS +0,00003, 1/6 | Rechazado | [dosier](../03-dosier-o5.md) |
| 26-12 | O5-B: fuerza dinámica | Cumple en histórico y segundas divisiones | Pendiente de confirmar | [dosier](../03-dosier-o5.md) |
| 26-12 | O5-C: lesionados conocidos por la mañana | Sin fuente permitida | No ejecutado | [dosier](../03-dosier-o5.md) |
| 27-12 | Regla de reajuste, primera versión | 21,9 % de falsas alarmas; se exigía el 5 % | Rechazada | [ficha](../registro/2026-12-27-criterio-reajuste.md) |
| 27-12 | Regla de reajuste, segunda versión | 3,3 % de falsas alarmas; 95 % de detección | Adoptada | [ficha](../registro/2026-12-27-criterio-reajuste.md) |
| 27-12 | Tiros de jugador: nivel de la temporada y referencias del último año | Log loss −0,0052 en 2026/27 y −0,0002 en cinco temporadas normales | Pendiente de confirmar | [ficha](../registro/2026-12-27-experimento-tiros-jugador.md) |
| 28-12 | Nivel europeo en tiros a puerta | −0,0073, 3/3 | Candidato, sin desplegar | [ficha](../registro/2026-12-28-nivel-eventos-europa.md) |
| 28-12 | El mismo nivel en tiros | −0,0041, 3/3, el intervalo incluye el cero | Rechazado | [ficha](../registro/2026-12-28-nivel-eventos-europa.md) |
| 28-12 | El mismo nivel en córners | +0,0020, 1/3 | Rechazado | [ficha](../registro/2026-12-28-nivel-eventos-europa.md) |
| 01-01 | Amarillas europeas: mezcla desplegada, repetida sin fuga | −0,0045 [−0,0082, −0,0008] contra la media europea, 3/3 | Confirmada | [ficha](../registro/2027-01-01-experimentos-pendientes.md) |
| 01-01 | Valor de plantilla en las faltas, sobre el nivel de liga | −0,00040, 5/5; 2026/27 no mejora | Rechazado | [ficha](../registro/2027-01-01-experimentos-pendientes.md) |
| 01-01 | Ritmo en casa y fuera, y cansancio, en cinco eventos | Como mucho 3/5 | Rechazado | [ficha](../registro/2027-01-01-experimentos-pendientes.md) |
| 01-01 | Recalibrar con 2026/27 (gamma, rho y temper; cada mes) | RPS +0,00011 y +0,00012, 331 partidos | Rechazado | [ficha](../registro/2027-01-01-experimentos-pendientes.md) |
| 01-01 | xG en los córners, revisado en el modelo desplegado | −0,00002 [−0,00011, +0,00007], 6/9 | Sin efecto medible; sigue desplegado | [ficha](../registro/2027-01-01-xg-corners.md) |
| 01-01 | Árbitro de la Premier en tarjetas | +0,0028, 0/5 | Rechazado | [ficha](../registro/2027-01-01-arbitro-premier.md) |
| 01-01 | Árbitro de la Premier en faltas | −0,0032, 3/5, el intervalo incluye el cero | Rechazado | [ficha](../registro/2027-01-01-arbitro-premier.md) |
| 01-01 | Árbitro relativo a su temporada, faltas | −0,0041, 8/10; 2026/27 no cumple | Candidato, sin desplegar | [ficha](../registro/2027-01-01-arbitro-premier.md) |
| 01-01 | Árbitro relativo a su temporada, tarjetas | −0,0004, 7/10, el intervalo incluye el cero | Rechazado | [ficha](../registro/2027-01-01-arbitro-premier.md) |
| 02-01 | Medir el nivel de goles del mercado sin su propia corrección | Más/menos 2,5: −0,000141 ± 0,000093, 5/6; 1X2 igual | Cumple el criterio; pendiente de desplegar | [ficha](../registro/2027-01-02-nivel-que-se-media-a-si-mismo.md) |

No es un experimento, sino una medición en vivo: el repaso de alineaciones baja el RPS
0,0080 ± 0,0069 en 113 partidos ([ficha](../registro/2027-01-01-alineaciones-en-vivo.md)).

## 3. Qué sostiene la tabla

- **Casi todo lo que mejoró el 1X2 traía información nueva:** forma al día, valor de
  plantilla, ausencias. La excepción es el reparto de pesos entre capas (julio).
- **Lo que solo cambiaba la forma del modelo, con los mismos datos, no mejoró:**
  árboles, dependencia entre goles, calibración vectorial, forma ajustada por rival.
- **Tres ideas parecían buenas por un error de medida** y se cazaron al repetirlas:
  el reparto entre el once (fuga de datos), las faltas en tarjetas y el árbitro (las dos
  medidas en un modelo distinto del que se sirve).
- **Cautela:** son muchas pruebas sobre las mismas seis temporadas. Alguna mejora
  pequeña puede ser azar, y por eso O5 se pre-registró.
