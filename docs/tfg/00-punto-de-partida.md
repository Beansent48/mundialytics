# Punto de partida del TFG

**Esto no es texto de la memoria.** Es la ficha de contexto: qué existía antes de
empezar el TFG, con qué cifras, y cómo se comprueba.

## El corte

|  |  |
|---|---|
| Commit | `a9c90c89da2da5a602c5fa5fe59ab001009b188d` (`a9c90c8`) |
| Fecha | 2026-10-20 |
| Asunto | *Track record: drift report 2026-10-19* |
| Versión publicada entonces | v0.63.0 |
| Commits previos | 304 de 358 |
| Commits del TFG | 386 a 2027-01-02, de los que unos 100 son publicaciones del registro de predicciones |
| Tag | `tfg-baseline` (apunta a este commit) |

Es el último commit antes de que arranque el trabajo de plataforma: al día
siguiente llega el plan de plataforma y la medición del arranque en frío. El
corte separa limpiamente **el modelo, que queda detrás**, de **la
industrialización, que es el TFG**.

**Nota sobre los SHA.** El 5 de noviembre de 2026 se reescribió la historia
completa del repositorio para eliminar trailers de coautoría de 335 de 382
commits (árboles y autores verificados idénticos). El SHA original del corte era
`0114c24`; el reescrito es el que aparece arriba. La etiqueta `tfg-baseline` se
creó sobre el reescrito y es la referencia fiable.

El repositorio arranca el 2026-06-29 ya en la versión v0.50, y el `CHANGELOG.md`
conserva historia hasta v0.49.4: hubo desarrollo anterior incluso sin control de
versiones. El encuadre de «proyecto previo» es demostrable.

### Cómo se verifica

```bash
git log -1 --format='%H %ad %s' --date=short tfg-baseline
git rev-list --count tfg-baseline
git rev-list --count tfg-baseline..HEAD
git show tfg-baseline:README.md
```

Clava el corte con una etiqueta, para que el tribunal compruebe el límite en
lugar de creérselo:

```bash
git tag -a tfg-baseline a9c90c8 -m "Punto de partida del TFG"
# Ya creada; verificar con: git log -1 tfg-baseline
```

## La línea base, y el problema que plantea

Cifras del `README.md` en el corte, sobre 10 080 partidos de las cinco grandes
ligas (2020/21–2025/26) contra el cierre de Bet365:

| Métrica | En el corte (20-10-2026) | Hoy (benchmark del 4-12-2026) |
|---|---|---|
| RPS 1X2 | 0.1998 | 0.1993 |
| Log loss 1X2 | 0.9846 | 0.9832 |
| Log loss O/U 2.5 | 0.6793 | 0.6791 |
| Brecha cubierta | 86 % | 87 % |

Referencias: el cierre de Bet365 da 0.1946, las tasas base dan 0.2308 y el reparto
uniforme 0.2356. La brecha alcanzable entre las tasas base y Bet365 es de
**0.0362 de RPS**, y el motor recorría el 85,7 % de ella en el corte.

**La diferencia entre las dos columnas es un solo cambio, posterior al corte:** el
peso de la tasa de xG pasó de 0.60 a 0.70 (`271167f`, v0.75.0, 28 de noviembre).
Mejora en 6 de 6 temporadas, pero el peso se eligió mirando esas mismas seis
temporadas y no consta un pre-registro. Si lo cuentas en la memoria, cuéntalo como
reajuste de un parámetro, no como el experimento de O5.

El último despliegue anterior al corte (v0.63.0, el afilado al contraste) cayó el
19 de octubre, un día antes. Consecuencias:

- El TFG **no hereda** ninguna mejora de métrica: cualquier ganancia de RPS hay
  que producirla dentro del alcance, partiendo de 0.1998.
- El proyecto ya acumula **siete experimentos** que concluyen que la distancia
  que queda hasta Bet365 es informativa y no algorítmica (diagnóstico de la
  brecha, techo del pronóstico de goles totales, dependencia entre goles, forma europea,
  nivel de liga para tiros, valores frescos, señales de motivación y descanso).
  La probabilidad de arrancar RPS significativo en unas semanas es baja.
- Por tanto **la memoria no se puede sostener sobre «he mejorado el RPS»**. Se
  sostiene sobre buenas prácticas, industrialización y evaluación rigurosa, con
  el intento de mejora declarado como experimento cuyo resultado puede ser
  negativo.

Perder ese apoyo no es grave si los objetivos se enuncian bien desde el principio.
Lo que sería grave es escribir el capítulo 1 prometiendo una mejora de métrica y
llegar al capítulo de resultados sin ella.

### Tres series de RPS que no se deben mezclar

Cifras en el corte. Con el motor de hoy, la primera es 0.1993 y la segunda 0.1998
(sobre 10 403 partidos): **0.1998 ya nombra dos cosas distintas**, así que di
siempre serie y fecha.

- **0.1998** — backtest sobre los 10 080 partidos con referencia de Bet365. Es la
  cifra de portada y la única comparable con Bet365.
- **0.2004** — el mismo backtest sobre todos los partidos con predicción,
  incluidos los que no tienen referencia de Bet365.
- **0.1976** — replay con la señal de alineación, que exige información
  disponible solo una hora antes del partido. No comparable con las otras dos.

Declara en cada tabla cuál usas.

## Los tres pilares de ciencia de datos que el TFG necesita

Con el modelo detrás del corte, hay que garantizar que la memoria no acabe siendo
solo contenedores y autenticación. Estos tres producen material sí o sí:

1. **Evaluación en vivo de la temporada 2026/27.** Las predicciones se registran
   antes del pitido inicial, con huella de modelo por fila, en
   `data/processed/logs/predictions_log.csv`. Es validación fuera de muestra
   genuina y se acumula por sí sola. Hay que agregarla **por eras de modelo**,
   porque la huella cambió al desplegar el nivel de goles externo y el afilado al
   contraste. Incluye calibración (diagramas de fiabilidad y error esperado de
   calibración) y comparación con el backtest.
2. **Monitorización del modelo en producción.** Detección de deriva, criterio de
   reajuste, alertas y garantía de cobertura. Es MLOps, y es ciencia de datos
   aplicada, no fontanería: ya existe un informe de deriva diario del que partir.
3. **Un intento de mejora acotado y pre-registrado.** Hipótesis, variable,
   criterio de éxito y número de folds **declarados antes** de ejecutar. Con el
   historial del proyecto, el resultado esperado es negativo, y registrado así
   vale como resultado. Es, de hecho, mejor ciencia que un positivo encontrado
   probando veinte cosas.

## Qué queda fuera: el sistema de partida

Se describe en la memoria con todo su peso —ahí está la mayor parte de la
computación de datos— pero no se reclama como trabajo de TFG.

- **Cadena de datos.** football-data.co.uk (2000/01–2025/26); ESPN como eje
  (temporada completa en una petición y plantilla por partido); FBref vía Kaggle;
  ClubElo propio calculado en local; Understat para el xG histórico; y xG propio
  extraído del comentario de texto de ESPN. Con el historial de degradación de
  proveedores detrás: Understat muerta, FBref y Sofascore devolviendo 403,
  fixturedownload caída entera. Resolución de nombres de equipo y jugador,
  normalización y construcción de la fundación.
- **Motor de partido.** Doble Poisson ataque-defensa por liga por máxima
  verosimilitud (Maher 1982 / Dixon-Coles 1997), Elo con reinicio de temporada,
  predictor dedicado de tasa de xG, forma reciente *walk-forward*, nivel de goles
  externo (la tasa de goles por liga y temporada que implica Bet365 en los
  partidos ya jugados, nunca en el que se predice), afilado al contraste.
- **Capa de pronósticos.** 1X2, marcador, número de goles (over/under), ambos
  marcan, primera parte y pronósticos de equipo y de jugador, con calibración de
  Platt.
- **Capa de competiciones.** Pronóstico de liga desde el punto actual y Champions,
  Europa League y Conference con formato suizo.
- **SquadLab.** Valoración por rol, cartas, draft, Champions histórica y partido
  simulado minuto a minuto.
- **Medición honesta.** Registro pre-partido, provenance por predicción, garantía
  de cobertura y trazabilidad de modelo (v0.53.0 y v0.62.0).

## Qué entra: la aportación del TFG

Hecho a 2 de enero de 2027:

1. **Arranque en frío** (21-oct, v0.64.0). De 28-56 s a 5-14 s por endpoint, y un
   cambio de motor de 115 s en la primera visita a 0.06 s. Medido con cronómetro,
   no a mano. Modelos cargados antes de que el servidor se declare listo,
   calendario servido desde disco y refrescado por detrás, `/health` convertido
   en sonda real, sitio ejecutado desde build de producción. Dos bugs silenciosos
   encontrados por el camino: una caché que se auto-invalidaba y una temporada
   que se escribía de un modo y se leía de otro.
2. **Capa de cuentas** (21-23 oct, v0.65.0 y v0.66.0). Postgres con herramienta de
   migración, acceso con Google o con correo, borrado de cuenta que arrastra lo
   que cuelga de ella (probado), filas propias por usuario, favoritos y
   preferencias que siguen a la persona entre dispositivos, partidas de SquadLab
   guardadas y limitador de peticiones.
3. **Licencia** (27-oct, v0.66.1). PolyForm Noncommercial 1.0.0.
4. **Catálogo reproducible de cartas** (1-4 nov, v0.66.2). Reservas de plantilla
   (#33) y catálogo determinista (#34): mismas entradas producen la misma carta.
   Nombres europeos resueltos al 100 %, duplicados de fixture eliminados, primera
   parte europea reconstruida desde ESPN.
5. **Auditoría de liquidación** (3-4 nov, v0.66.3, #36). Las predicciones
   comprobadas pasaron de 192 a 309 de 412 (cero sin comprobar con resultado
   disponible). Seis bugs de liquidación corregidos: ficha en
   `registro/2026-11-03-liquidacion-predicciones.md`.
6. **Siete hallazgos del arranque en frío, corregidos** (11-nov, v0.67.1,
   `ed1fcd6`). Catalogados el 4 de noviembre en
   `registro/2026-11-04-hallazgos-sin-arreglar.md`.
7. **Contenerización** (v0.67.0, #35): API, web, base de datos y refresco en una
   pila de Docker Compose. Ficha en `registro/2026-11-03-dockerizacion-despliegue.md`.
8. **Operación en la nube** (24-nov en adelante). La pasada diaria corre en GitHub
   Actions, que es quien escribe el registro de predicciones y publica el informe
   de deriva.
9. **Auditoría de diciembre** (4 a 7-dic, #45 a #57). Pronósticos de equipo y
   jugador recuperados, pronósticos europeos en la nube y tiempos de la API.
10. **Cuentas y modo liga** (25-dic). Logros que no se pueden falsear, privacidad
    y modo liga de SquadLab: fichas del 25 de diciembre.
11. **Experimento pre-registrado, O5** (26-dic, #61). Una hipótesis rechazada, otra
    pendiente de confirmar y otra sin fuente permitida: [dosier](03-dosier-o5.md).
12. **Juegos, cartas y clasificación** (26 y 27-dic, #62 y #63), y auditoría de la web
    con su accesibilidad.
13. **Criterio de reajuste y evaluación de la deriva por despliegue** (27-dic, #65).
14. **Repaso de alineaciones y evaluación europea** (27 y 28-dic, #67 y #68). El repaso
    pasó de llegar a 7 de 147 partidos a 11 de 11 en los primeros días.
15. **Experimentos de eventos** (27-dic a 1-ene, #66, #69 y #72 a #74): tiros de jugador,
    eventos europeos, árbitro, xG en córners y recalibración. **Nada desplegado.**

Por hacer:

1. **Publicación de la web** en un VPS, con lo que eso arrastra: dominio, TLS,
   copias de seguridad, secretos, despliegue repetible. No está entre los objetivos
   O1 a O6, así que no debe bloquear la memoria.
2. **Las dos confirmaciones con partidos futuros:** los tiros de jugador, desde el 1 de
   marzo de 2027, y la fuerza dinámica de O5, después del 30 de junio. Cada una se
   ejecuta una sola vez.

## Volumen, con honestidad

No uses el recuento de líneas: los diffs están dominados por CSV de datos y
registros de predicciones. Usa commits, versiones publicadas (v0.64.0 → v0.66.1 y
las que vengan) y las fichas del registro de trabajo en `docs/tfg/registro/`.

## La tesis: un sistema prometedor con huecos, endurecido para producción

Este es el hilo que une todo el TFG, y conviene enunciarlo en el capítulo 2
porque reordena lo que cuenta como resultado.

El punto de partida es un motor **que funciona**: 0.1998 de RPS, el 86 % de la
brecha alcanzable contra una casa afilada, y una web que lo sirve. Pero funciona
como funciona un prototipo: con huecos que no se manifiestan como errores, sino
como cifras plausibles. Y una cifra plausible no despierta a nadie.

La aportación del TFG no es subir la métrica —ya quedó dicho que arranca en su
mejor valor y que el techo es informativo—, sino **convertir ese prototipo en un
sistema de producción**, y el catálogo de defectos encontrados por el camino es
la prueba de que hacía falta. Hasta ahora, y todos reales, fechados y corregidos
con su medición:

| Defecto | Síntoma | Por qué no se veía |
|---|---|---|
| La ficha re-ejecutaba el motor ya ajustado con el resultado | «esto predijimos» decía 53,8 % donde el registro decía 48,1 % | la página respondía, solo que con otra cifra |
| El RPS publicado se mantenía a mano | 0.2025 escrito mientras el motor iba a 0.2008 | nadie compara un número con su generador |
| Un paso fallido reportaba éxito | tres días de 403 y la pasada decía OK | el código de salida era 0 |
| Las predicciones europeas no se comprobaban | 0 de 162 filas cruzaban | el 1X2 seguía puntuando al 83 % |
| Los partidos reprogramados se tiraban | 4 partidos jugados, dados por no predichos | el total bajaba, no fallaba |
| La foundation iba por detrás del calendario | la jornada más reciente nunca se comprobaba | sesgo sistemático, no error |
| La ventana de fechas copiaba solo los goles | 644 predicciones sin comprobar | parecía falta de cobertura |
| La caché de `/fixtures/day` se auto-invalidaba | tres peticiones idénticas pagaban las tres (6,67 s → 0,051 s al arreglarlo) | la clave incluía los mtime de unos CSV que construir la respuesta reescribía: calcular el valor movía la clave que debía encontrarlo |
| `/health` dejó de ser una sonda | devolvía 503 mientras cargaba modelos | **el comentario del propio código afirmaba lo contrario** |
| `gh pr merge --auto` salía con código 0 sin hacer nada | el repo tiene `allow_auto_merge: false` | el código de salida decía éxito |
| Resolver un conflicto de `pyproject.toml` al lado equivocado | la licencia volvía de PolyForm a MIT | parece un conflicto de versión y es de términos legales |
| La temporada se escribía de un modo y se leía de otro | divergen en julio | en julio nadie mira |
| El xG llevaba dos correcciones para la misma inflación | 4,8 % de λ | ambas correcciones eran razonables por separado |
| La forma reciente se leía de una lista sin fechas | 13 de 96 equipos tasados con forma de temporadas viejas | RPS 0.2203 donde el resto daba 0.1941 |
| Ningún partido europeo podía liquidar primera parte | 172 de 519 sin marcador al descanso | el pronóstico seguía puntuando, con menos partidos |
| Siete clubes europeos inencontrables por nombre | `københavn` se escribía `k benhavn` | `ä` sí se transliteraba, así que parecía arbitrario |
| 25 partidos europeos registrados dos veces | `porto vs man city` y `fc porto vs manchester city` | un control de duplicados por texto no ve ninguno |
| El aviso de «calentando» se cacheaba como página | una página regenerada durante el refresco podía servir el error hasta una hora | la petición siguiente a la API ya respondía bien |
| Un checkout borraba la caché de nivel de goles de los demás | 28,5 s de recálculo en cada arranque | solo parecía lento |
| El calendario temporal tenía un nombre fijo | dos procesos podían mezclar escrituras | solo en la ventana del refresco |
| La versión de los datos se leía dos veces por petición | una petición podía pagar el ajuste completo | solo si el refresco caía entre las dos lecturas |
| El calendario cacheado se compartía sin copiar | quien lo modificara lo alteraba para todos | nadie lo modificaba todavía |
| Pronósticos de equipo y jugador caídos del 25-nov al 4-dic | fichas sin esos pronósticos y registro sin ellos | la API capturaba el error y servía el resto |
| La nube no pronosticaba partidos europeos | ninguna fila europea en su pasada | la ejecución salía en verde |
| El draft de liga de SquadLab solo repartía leyendas | 60 de 60 cartas sin un jugador actual | siempre había cinco cartas que elegir |
| La fuerza de los clubes restaba la defensa en vez de sumarla | el Atlético salía 15.º de LaLiga y se sustituía por defecto a un club que no era el más débil | la lista estaba completa y ordenada, solo que mal |
| El informe de deriva comparaba los goles de un equipo con los de los dos | 74,0 % pronosticado y 92,4 % «ocurrido»; en realidad, 75,9 % | la alarma sonaba, pero por el motivo equivocado |
| El veredicto de deriva se juzgaba por huella, que dura una semana | 8 de 10 avisos «sin datos aún» | parecía prudencia |
| El repaso de alineaciones no llegaba a los partidos | 7 de 147 repasados en diciembre | al no encontrar partidos cerca, la tarea terminaba en verde |
| Los tiros, córners, faltas y tarjetas europeos no se evaluaban | 2.904 pronósticos de 242 partidos sin nota | se publicaban con normalidad y nadie los comparaba |
| La nube perdió su copia de los datos | una pasada de 2 h 4 min en vez de unos 12 minutos | lo reconstruyó todo y terminó en verde |
| La prueba de las amarillas europeas se evaluaba con partidos ya vistos | −0,0046 publicado; −0,0045 sin la fuga | un comentario del guion la daba por buena |

Son 32 defectos **corregidos**. Los cinco que siguen al de los partidos duplicados
se catalogaron el 4 de noviembre en
[`registro/2026-11-04-hallazgos-sin-arreglar.md`](registro/2026-11-04-hallazgos-sin-arreglar.md)
y se corrigieron el 11 (`ed1fcd6`), junto con dos de puro desperdicio que no se
cuentan aquí. Esos cinco se encontraron leyendo el código y varios no se manifestaban con el
tráfico de entonces: cuéntalos como riesgos corregidos, no como incidentes.

Fuera de la cuenta queda el **ajuste por árbitro**: la documentación lo daba por
desplegado y nunca actuó, porque ESPN no da el nombre antes del partido. Se ha
corregido lo que se decía de él, no su funcionamiento
([ficha](registro/2027-01-01-arbitro-premier.md)).

El patrón se repite y es el material de la memoria: **ninguno de estos fallos
avisó a quien podía arreglarlo**. O no levantaban una excepción, o alguien la
capturaba, y el sistema seguía respondiendo con algo creíble. Por eso la respuesta
no puede ser «arreglarlos», sino construir lo que los detecta —registro
pre-partido con huella de modelo, garantía de cobertura, auditoría de liquidación
en dos niveles, informe de deriva, tests como verja— y eso es ingeniería de datos
y MLOps, no fontanería.

Dos corolarios que también son resultado:

1. **El techo no es algorítmico, es informativo.** Frente a Bet365 no
   falta modelo, falta información. Siete experimentos lo sostienen con cifras,
   y el único nivel de goles que valida es el **externo**, el que implica Bet365.
2. **Un sistema vale lo que vale su medición.** Es la frase que conecta el
   capítulo 4 con el 8: la validación en vivo solo significa algo porque antes
   se arregló lo que la medía.
