# Estructura de la memoria: secciones y de qué se alimentan

Andamiaje, no redacción. Cada sección dice **qué va dentro**, **qué material la
alimenta** y **qué falta por generar**. El texto lo escribes tú.

Convención: *(listo)* el material existe y solo hay que contarlo; *(generar)* hay
que producir una tabla, figura o medición; *(tuyo)* depende de información que
solo tienes tú.

Peso orientativo con el corte del 20 de octubre: los capítulos 5, 6, 7 y 8 son el
cuerpo del trabajo. El 5 es largo porque ahí está la computación de datos; los
otros tres son la aportación.

---

## Numeración

Sigue el índice de la entrega inicial (14 apartados). Las fichas del registro
anteriores al 25 de diciembre usan la numeración antigua de este documento:

| Antes | Ahora |
|---|---|
| 1.4 Objetivos | 2 |
| 2 Estado del arte | 3 Marco teórico |
| 3 Sistema de partida | 5 |
| 4 Metodología | 4 |
| 5 Industrialización | 6 |
| 6 Monitorización | 7 |
| 7 Evaluación en vivo | 8 |
| 8 Intento de mejora | 9 |
| 9 Resultados y 10 Discusión | 10 |
| 11 Conclusiones | 12 |

---

## 1. Introducción

| Apartado | Contenido | Material |
|---|---|---|
| 1.1 | Motivación personal: Erasmus en Dortmund, convención de estadística deportiva en Brescia | *(tuyo)* |
| 1.2 | Contexto: analítica deportiva y la probabilidad de cierre de Bet365 como referencia de calidad | bibliografía |
| 1.3 | Punto de partida: el proyecto previo, con commit y fecha | `00-punto-de-partida.md` *(listo)* |
| 1.4 | Alcance y exclusiones | `00-punto-de-partida.md` |
| 1.5 | Estructura de la memoria | este documento |

## 2. Objetivos

Los seis ya están presentados (O1 a O6). Estado a 2 de enero de 2027:

| Objetivo | Estado | Material |
|---|---|---|
| O1. Catálogo de defectos | 32 corregidos y documentados | tabla de `00-punto-de-partida.md` y fichas |
| O2. Contenerización | construida (v0.67.0) y en `master` | ficha del 3 de noviembre |
| O3. Monitorización de la deriva | **ver el aviso** | `market_drift.json`, `scripts/report_market_drift.py` |
| O4. Evaluación en vivo por eras | en marcha, se acumula sola | ficha del 11 de noviembre y su actualización |
| O5. Experimento pre-registrado | una hipótesis rechazada, otra respaldada por validación externa y pendiente de confirmar, otra sin fuente permitida | [dosier](03-dosier-o5.md) |
| O6. Tests en integración continua | Python (3.10 y 3.12), tipos y lint de la web, build y cuentas contra un Postgres real, imágenes | `.github/workflows/tests.yml`, ficha del 25 de diciembre |

**Aviso sobre O3 y la introducción presentada.** El texto entregado dice que el
sistema de partida no tenía monitorización de deriva ni registro verificable de
predicciones. En `tfg-baseline` ya estaban las dos cosas:

| Qué | Desde | Cómo se comprueba |
|---|---|---|
| Registro previo al partido, con huella de modelo | antes del corte | `git show tfg-baseline:data/processed/logs/predictions_log.csv` (columna `model_fp`) |
| Informe diario de deriva | 2026-09-29, v0.59.0 (`eccb56e`) | `git show tfg-baseline:data/processed/logs/market_drift.json` |

Un tribunal lo ve en un minuto. Lo defendible es que el TFG **amplía** esa
monitorización: liquidación auditada, publicación desde la nube, criterio de
reajuste y alertas. Coméntalo con el tutor.

**Es el capítulo crítico con este corte.** Enuncia los objetivos sobre lo
que puedes garantizar —industrializar el sistema, evaluarlo en vivo, monitorizar
su deriva, ejecutar un experimento de mejora con resultado publicable sea cual
sea— y **no** sobre una mejora de RPS que todavía no existe. Si prometes la
mejora en el capítulo 2, el 9 tendrá que explicar por qué no está.

## 3. Marco teórico

| Apartado | Contenido |
|---|---|
| 3.1 | Modelos de goles: Poisson independiente, Maher, Dixon-Coles, Poisson bivariante |
| 3.2 | Valoración de fuerza: Elo y variantes en fútbol |
| 3.3 | xG: construcción, usos y límites |
| 3.4 | Pronósticos de referencia: por qué la probabilidad de cierre de Bet365 es el listón de comparación |
| 3.5 | Evaluación de pronósticos probabilísticos: RPS, log loss, Brier, calibración |
| 3.6 | Buenas prácticas y MLOps: validación temporal, trazabilidad, deriva, reproducibilidad |
| 3.7 | El hueco que ocupa este trabajo |

El 3.6 es el que justifica el corte: si el estado del arte dice que un modelo sin
monitorización ni trazabilidad no es un sistema, el TFG tiene su tesis servida.
*(generar bibliografía)*

## 4. Metodología y protocolo de evaluación

| Apartado | Contenido |
|---|---|
| 4.1 | Por qué RPS y log loss, y por qué el acierto no sirve |
| 4.2 | Validación temporal: *walk-forward*, un fold por temporada, nada aleatorio |
| 4.3 | Regla de despliegue: baseline intocable, experimentos en guiones aparte o tras banderas, se despliega solo lo que mejora fuera de muestra en la mayoría de folds |
| 4.4 | Pre-registro: hipótesis y criterio de éxito antes de ejecutar |
| 4.5 | Registro de resultados negativos |
| 4.6 | Reproducibilidad: entorno fijado, tests como verja, CI |
| 4.7 | Amenazas a la validez: fugas, deriva de temporada, cobertura desigual, una sola referencia externa (Bet365) |

Ya practicas todo esto; aquí solo hay que enunciarlo como protocolo y citarlo.
El 4.4 es lo que convierte el capítulo 9 en ciencia y no en búsqueda de un
resultado bonito.

## 5. El sistema de partida y su cadena de datos

Capítulo largo y descriptivo. Aquí está «la chicha», y no se reclama como
aportación. Estructúralo como el recorrido del dato, no como un catálogo:

| Apartado | Contenido | Material |
|---|---|---|
| 5.1 | Fuentes: qué da cada proveedor, cobertura y licencia | *(listo)*, anexo B |
| 5.2 | Degradación de proveedores: Understat muerta, FBref y Sofascore con 403, fixturedownload caída, y las respuestas construidas (ESPN como eje, Kaggle, xG desde comentario de texto) | *(listo)* |
| 5.3 | Ingesta y normalización: resolución de nombres de equipo y jugador, alias, deduplicación | *(listo)* |
| 5.4 | La fundación: esquema, claves, validación cruzada entre fuentes | *(listo)*, anexo C |
| 5.5 | Variables: fuerza ataque-defensa, Elo, xG, forma *walk-forward*, nivel de goles externo (variable exógena: tasa de goles por liga y temporada implícita en Bet365, solo de partidos ya jugados) | *(listo)* |
| 5.6 | El motor: doble Poisson por máxima verosimilitud, matriz de marcador, coherencia entre pronósticos | *(listo)* |
| 5.7 | Capa de pronósticos de equipo y de jugador, con calibración | *(listo)* |
| 5.8 | Capa de competiciones y simulación Monte Carlo | *(listo)* |
| 5.9 | SquadLab: valoración por rol, cartas, draft, minuto a minuto | *(listo)* |
| 5.10 | Producto web, API y operación diaria | `docs/img/` *(listo)* |
| 5.11 | Estado medido en el corte | tabla de `00-punto-de-partida.md` |

El 5.2 es el apartado más interesante del capítulo y el más fácil de contar: es
una historia real de robustez frente a fuentes que se caen.

## 6. Industrialización

| Apartado | Contenido | Material |
|---|---|---|
| 6.0 | **Catálogo de defectos**: qué tenía de prototipo el sistema de partida, con el síntoma y la causa de cada fallo | tabla en `00-punto-de-partida.md` y las fichas de `registro/` *(se llena solo)* |
| 6.1 | Diagnóstico y corrección del arranque en frío, con medición antes y después | `docs/COLD_START_DIAGNOSIS.md` *(listo)* |
| 6.2 | Capa de cuentas: modelo de datos, autenticación, aislamiento por usuario, borrado en cascada | `docs/USER_ACCOUNTS_DESIGN.md` *(listo)* |
| 6.3 | Contenerización: composición reproducible de API, web y base de datos | ficha del 3 de noviembre; en `master` desde el 11 de noviembre (#35) *(listo)* |
| 6.4 | Despliegue: VPS, dominio, TLS, secretos, copias de seguridad, despliegue repetible | *(por hacer, depende de 6.3)* |
| 6.5 | Integración continua y la suite de tests como verja | [anexo D](anexos/D-reproducibilidad.md) *(listo)* |

Encuádralo como ingeniería de datos y MLOps: de prototipo de un usuario en un
portátil a servicio multiusuario reproducible y publicado. No como «hacer la web».

El 6.0 es el apartado que **justifica el capítulo entero**, y conviene abrirlo con
él. Sin el catálogo, industrializar parece una decisión de gusto; con él, es la
respuesta a 32 defectos corregidos y fechados, de los cuales **ninguno avisó a
quien podía arreglarlo**: el sistema seguía respondiendo con algo creíble. Ese es el argumento, y la tabla está montada en
`00-punto-de-partida.md`. Cada defecto nuevo que aparezca mientras trabajas suma
una fila, así que no lo dejes para el final: ve añadiéndolo.

## 7. Monitorización del modelo en producción

| Apartado | Contenido | Material |
|---|---|---|
| 7.1 | Qué se registra de cada predicción: huella de modelo, lambdas, cutoff, provenance | *(listo)* |
| 7.2 | Garantía de cobertura: por qué un hueco silencioso es peor que un fallo ruidoso | *(listo)* |
| 7.3 | Informe de deriva: recuentos por partido y calibración de la línea | *(listo)* |
| 7.4 | Criterio de reajuste y alertas | ficha del 27 de diciembre, `figuras/tfg-3` *(listo)* |
| 7.5 | Incidentes reales y lo que se aprendió de ellos | *(listo)* |

El 7.5 tiene material contado y fechado: la contaminación de plantillas al
rellenar un fichero de producción, la caché que se auto-invalidaba, los diez días
en que los pronósticos de jugador no se registraron, el repaso de alineaciones que
llegaba a 7 de 147 partidos y terminaba en verde, y la caché de la nube que GitHub borró
(fichas del 27 de diciembre y del 1 de enero). Un capítulo de incidentes y
guardarraíles se defiende muy bien.

## 8. Evaluación en vivo de la temporada 2026/27

El capítulo con más valor. Figuras y cifras de 8.2 a 8.4 en la ficha «Anexos B y G» del
27 de diciembre *(listo; se regeneran con `scripts/tfg/figures.py`)*.

| Apartado | Contenido |
|---|---|
| 8.1 | Diseño: predicciones registradas antes del pitido inicial, sin posibilidad de reajuste posterior |
| 8.2 | RPS y log loss en vivo, **agregados por eras de modelo** |
| 8.3 | Calibración: diagramas de fiabilidad y error esperado de calibración |
| 8.4 | En vivo contra backtest: ¿se sostiene el RPS del backtest (0.1998 en el corte, 0.1993 hoy) fuera del periodo de ajuste? |
| 8.5 | Desglose por liga y por tipo de pronóstico |
| 8.6 | Cobertura: cuántos partidos se predijeron de los que se jugaron, y por qué faltó alguno |
| 8.7 | Repaso de alineaciones en vivo, según los titulares que faltan: [ficha](registro/2027-01-01-alineaciones-en-vivo.md) *(listo; exploratorio, 113 partidos)* |

Fuente: `data/processed/logs/predictions_log.csv`, con
`scripts/tfg/score_live_track_record.py`. El guion agrupa por huella y también por
despliegue, porque la huella cambia en cada reajuste y deja muestras muy pequeñas. La separación por eras es
obligatoria: la huella del modelo cambió al desplegar el nivel de goles externo y el
afilado al contraste, y mezclarlas haría la cifra ilegible.

## 9. Intento de mejora del modelo

Un experimento, pre-registrado, con el resultado que salga. *(listo, salvo la fase
confirmatoria)* Cifras, figuras y límites en el [dosier](03-dosier-o5.md).

| Apartado | Contenido |
|---|---|
| 9.1 | Hipótesis, variable propuesta y de dónde viene la información |
| 9.2 | Criterio de éxito declarado antes: delta mínima y número de folds |
| 9.3 | Diseño y datos |
| 9.4 | Resultado |
| 9.5 | Veredicto y qué dice sobre el techo informativo |

Además del experimento principal hay otros posteriores, todos sin desplegar, que puedes
contar en 9.5 o dejar en el anexo G. El más útil es el del
[árbitro](registro/2027-01-01-arbitro-premier.md): una mejora medida en un modelo suelto
empeoraba el que de verdad se sirve. El de
[amarillas europeas](registro/2027-01-01-experimentos-pendientes.md) enseña a cazar una fuga.

## 10. Resultados y discusión

| Apartado | Contenido | Estado |
|---|---|---|
| 10.1 | Rendimiento del sistema antes y después | *(listo)* |
| 10.2 | Capacidades nuevas: multiusuario, reproducible, publicado | *(listo / por hacer)* |
| 10.3 | Resultado de la evaluación en vivo | *(listo)*; regenera las cifras con `scripts/tfg/` antes de entregar |
| 10.4 | Resultado del experimento de mejora | *(listo, salvo la fase confirmatoria)*, [dosier](03-dosier-o5.md) |
| 10.5 | Cumplimiento de los objetivos O1 a O6, uno por uno | tabla del capítulo 2 *(listo)* |

### Discusión

Por qué el techo es informativo y no algorítmico, y qué implica para cualquier
modelo construido solo con datos públicos de partido. Limitaciones: una sola
referencia externa, cinco ligas, Poisson independiente como base. La licencia
no comercial.

## 11. Objetivos de Desarrollo Sostenible

Apartado del índice presentado que esta estructura no recogía. *(tuyo)*: qué ODS
eliges y qué extensión pide la normativa.

## 12. Conclusiones y trabajo futuro

## 13. Referencias

Las cinco de la entrega inicial y la lista del final de este documento.

## 14. Anexos

| Anexo | Contenido | Estado |
|---|---|---|
| A | Registro de trabajo del TFG, generado desde `docs/tfg/registro/` | *(se llena solo si sigues la convención)* |
| B | Inventario de fuentes: cobertura, licencia, estado | [B-fuentes](anexos/B-fuentes.md) *(listo; cuatro puntos por resolver)* |
| C | Esquema de la fundación, del registro y de las cuentas | [C-esquemas](anexos/C-esquemas.md) *(listo)* |
| D | Reproducibilidad: entorno, comandos, suite de tests | [D-reproducibilidad](anexos/D-reproducibilidad.md) *(listo)* |
| E | Capturas del producto | `docs/img/` *(listo)* |
| F | Delimitación verificable del punto de partida | *(listo)* |
| G | Registro histórico de experimentos del proyecto previo, con cifras | [G-experimentos](anexos/G-experimentos.md) *(listo)* |
| H | **Catálogo de defectos**: uno por fila, con síntoma, causa, corrección, commit y **por qué no saltó ninguna alarma** | tabla en `00-punto-de-partida.md` *(se llena solo)* |

El anexo G merece la pena aunque sea de antecedentes: una tabla con los
experimentos previos y sus veredictos sostiene el argumento del techo informativo
de la discusión (capítulo 10) sin reclamarlos como trabajo propio del TFG.

El anexo H es el que sostiene la tesis. La columna que importa no es la
corrección, es la última: **por qué no saltó ninguna alarma**. Son 32 defectos y
ninguno avisó a quien podía arreglarlo, porque el sistema seguía respondiendo con
algo creíble. Eso es lo que justifica todo el capítulo 6, y es un
argumento que casi ningún TFG puede hacer con datos propios.

---

## Formato: reglas que conviene fijar antes de escribir

1. **Toda cifra lleva tres cosas**: dentro o fuera de muestra, folds que mejoran
   sobre el total, y contra qué línea base. Una delta suelta no significa nada.
2. **No mezcles las tres series de RPS** (ver `00-punto-de-partida.md`); declara
   la serie en el pie de cada tabla.
3. **Signos coherentes**: en RPS y log loss, menos es mejor. Si escribes −0.00128,
   aclara en el pie que el signo negativo indica mejora.
4. **Decimales**: cuatro para RPS y log loss, cinco solo cuando la delta lo exija.
   No cambies de precisión entre tablas.
5. **Nombres de modelo**: usa la huella, no «el modelo nuevo».
6. **Idioma**: el repositorio está en inglés y la memoria en español. Decide una
   vez si traduces nombres de fichero y de versión —yo los dejaría en original,
   entre comillas— y sé consistente.
7. **Figuras**: numeradas, con pie que diga la conclusión, no el contenido.
8. **Cifras de tests**: siempre las de un checkout limpio, nunca las locales.
9. **Extensión orientativa**: 60–90 páginas sin anexos, con los capítulos 5 a 8
   ocupando más de la mitad.

### Bibliografía de arranque, por verificar y completar

- Maher (1982), modelos de Poisson para resultados de fútbol.
- Dixon y Coles (1997), corrección de dependencia entre goles y ponderación temporal.
- Karlis y Ntzoufras (2003), Poisson bivariante en fútbol.
- Epstein (1969), origen del *ranked probability score*.
- Constantinou y Fenton (2012), por qué el RPS es la regla adecuada aquí.
- Hvattum y Arntzen (2010), valoraciones Elo como predictor.

Para el 3.6 necesitarás además referencias de MLOps y de validación temporal en
series; pregunta a tu tutor qué línea prefiere. Comprueba títulos y años antes de
citar.

---

## Lo que me falta de ti

1. **Erasmus en Dortmund**: curso, universidad de destino, asignaturas o proyectos
   relacionados, y si hubo contacto con clubes o con gente del sector.
2. **Convención de Brescia**: nombre exacto del evento, fecha y qué te llevaste.
3. **Datos académicos**: universidad, grado, tutor, y si ya hay anteproyecto
   presentado y con qué título y alcance.
4. **Normativa**: plantilla oficial, extensión exigida, estilo de citas y
   convocatoria de entrega.
5. **Si el tutor ya ha aceptado** que el TFG continúe un proyecto propio previo.
