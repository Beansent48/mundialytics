# O5: tres hipótesis para el experimento pre-registrado

**Propuestas del 2026-12-25, tal como se escribieron antes de ejecutar.** Al elegir una se
copia a una ficha de `registro/` y se hace commit **antes** de escribir el código:
la fecha de ese commit es la prueba del pre-registro.

## Comparación

| | A. Expulsiones | B. Fuerza dinámica | C. Lesiones |
|---|---|---|---|
| Idea | un partido jugado con diez enseña menos | la fuerza cambia partido a partido | saber quién está lesionado antes de la convocatoria |
| ¿Probada antes? | no consta | **a medias, con resultados ya vistos** | la fuente no; su techo sí |
| Datos | en disco | en disco | hay que descargarlos |
| ¿Historia válida como confirmación? | sí | no | sí, con reservas |
| Probabilidad de mejorar | baja o media | la más alta | baja: techo conocido |
| Riesgo de plazo | bajo | medio: solo confirma al acabar la liga | medio: permiso y descarga |

**Recomendación: A.** Es la única sin resultados previos, con los datos completos y
sin parámetros que ajustar. Lo más probable es un efecto pequeño o nulo, y un nulo
aquí también responde a la pregunta.

## Reglas comunes

- **Métrica principal:** RPS del 1X2, diferencia emparejada contra el motor desplegado.
- **Muestra:** seis temporadas, 2020/21 a 2025/26, 10.403 partidos, prediciendo siempre
  con datos anteriores. Los dos brazos se reajustan cada semana.
- **Criterio propuesto, las cuatro condiciones a la vez:**
  1. mejora media de al menos 0,0005 de RPS;
  2. mejora en 5 de 6 temporadas;
  3. intervalo al 95 % por debajo de cero, con bootstrap por jornadas;
  4. log loss del más/menos de 2,5 goles no empeora más de 0,0005.
- **Una sola variante principal.** Cualquier otra se declara exploratoria.
- **Se ejecuta una vez.** Si aparece un error de código, se corrige y se anota.
- El motor desplegado no se toca: guion aparte.

### Qué tamaño de efecto se puede ver

Calculado con la dispersión de un cambio ya desplegado, el valor de plantilla
(desviación 0,0318 por partido; potencia del 80 %, 5 % unilateral). Un cambio más suave
tendría menos dispersión y se vería algo mejor.

| Muestra | Partidos | Efecto mínimo detectable |
|---|---|---|
| Seis temporadas | 10.403 | 0,0008 |
| Lo que queda de 2026/27 | unos 1.140 | 0,0023 |

Los cambios desplegados han valido alrededor de 0,001. **Lo que queda de temporada no
basta por sí solo para confirmar una mejora de ese tamaño.**

## A. Descontar los partidos con expulsión

- **Hipótesis:** el marcador de un partido con expulsión refleja en parte la inferioridad
  numérica. Si pesa menos al estimar la fuerza de los equipos, el 1X2 mejora.
- **Variable:** el peso del partido en el ajuste de ataque y defensa se multiplica por
  la fracción jugada once contra once: minuto de la primera roja / 90, con máximo 1.
  No hay nada que ajustar.
- **Datos:**
  - Rojas por partido: cobertura del 99,9 % o más desde 2014/15. Hay al menos una en
    entre el 15 % y el 21 % de los partidos.
  - Minuto: eventos de Transfermarkt (volcado de Kaggle), sin nulos en las rojas de las
    cinco ligas. Entre el 31 % y el 41 % llegan antes del minuto 60.
  - El 81 % de los partidos evaluados tiene alguna roja en los cinco anteriores de uno
    de los dos equipos.
- **Riesgos:**
  - Una roja al 85' apenas cambia el peso: el efecto puede quedar por debajo de 0,0005.
  - Las expulsiones no son azar. Un equipo que ve muchas rojas quizá es así, y
    descontarlas borraría información.
  - El volcado termina en mayo de 2026. Para desplegarlo haría falta otra fuente del
    minuto; para el experimento, no.
- **Por cerrar antes del registro:** si el peso se aplica también a la forma reciente. Propongo
  que no, para medir una sola cosa.
- **Si sale nulo:** el ruido de las expulsiones ya se promedia solo.

## B. Fuerza de los equipos que evoluciona partido a partido

- **Hipótesis:** actualizar ataque y defensa tras cada partido predice mejor que un
  ajuste con decaimiento de 365 días, también dentro del motor completo.
- **Lo que ya se ha visto:** `scripts/experiment_dynamic_strength.py` (sin subir) dejó
  resultados en cinco temporadas; falta 2023/24. Comparado con un ajuste cada 30 días, solo la capa
  de fuerza:

| Temporada | RPS dinámico | RPS estático | Diferencia |
|---|---|---|---|
| 2020/21 | 0,2050 | 0,2052 | −0,0002 |
| 2021/22 | 0,2001 | 0,2014 | −0,0013 |
| 2022/23 | 0,2042 | 0,2070 | −0,0028 |
| 2024/25 (piloto) | 0,1993 | 0,2014 | −0,0021 |
| 2025/26 (piloto) | 0,2026 | 0,2030 | −0,0005 |

- **Consecuencia:** repetirlo sobre esas temporadas y llamarlo pre-registrado sería falso.
  Habría que declarar la historia como exploratoria y fijar como confirmación los
  partidos que aún no se han jugado.
- **Criterio propio:** configuración congelada antes de la primera jornada evaluada;
  mejora media con su intervalo al acabar la liga. Se declara de antemano que un
  intervalo que incluya el cero es «no concluyente», no «no funciona».
- **Riesgos:**
  - Con unos 1.140 partidos, lo más probable es un «no concluyente».
  - La ganancia puede desaparecer dentro del motor, que ya usa forma, xG y valor de
    plantilla.
  - El piloto y la tanda larga pueden llevar parámetros distintos: no quedaron guardados.
- **Si sale nulo:** la memoria corta ya la aportan las otras capas.

## C. Lesionados conocidos por la mañana

- **Hipótesis:** la lista pública de lesionados mejora la predicción de la mañana, que hoy
  solo sabe quién faltó en la convocatoria anterior.
- **Techo ya medido:** conocer la convocatoria real vale −0,0012 de RPS (6/6). La señal
  actual de la mañana vale −0,0003 (6/6) y cubre el 41 % de las ausencias. Lo máximo que
  queda por ganar es cerca de 0,0009.
- **Variable:** valor de mercado de los titulares habituales lesionados ese día, sobre el
  total de los habituales. Un parámetro, ajustado dejando fuera cada temporada.
- **Línea base propia:** el motor con la señal actual de la mañana.
- **Datos:** historiales de lesiones de Transfermarkt, sin descargar. Una nota de
  septiembre estima unos 4.350 jugadores y 3,6 horas a ritmo lento. Antes hay que
  volver a comprobar las condiciones de uso.
- **Riesgos:**
  - El historial se completa a posteriori: puede contener lesiones que esa mañana no eran
    públicas. Eso infla el resultado.
  - El efecto máximo está al borde de lo detectable.
  - Son datos de salud de personas identificables. Conviene consultarlo con el tutor.
- **Si sale nulo:** la convocatoria contiene casi todo lo útil, y no se sabe antes.

## Descartadas por estar ya probadas

Correlación entre goles (cópulas, bivariante), recalibrar γ/ρ/temperatura, nivel de goles
propio, ventaja de campo, ascendidos con corrección fija, descanso, motivación,
cambio de entrenador, sanciones, ClubElo y forma europea. Los datos de eventos dieron
señal en 2017/18, pero no hay fuente gratuita actual.

## Decisión (2026-12-26)

Se eligieron las tres. El registro vigente es
[la ficha de pre-registro](registro/2026-12-26-o5-preregistro.md). C no se puede hacer con
Transfermarkt: su licencia prohíbe los usos de IA.

**Corrección.** La propuesta B dice que el motor usa un «decaimiento de 365 días». Es
falso: el ajuste de ataque y defensa desplegado no tiene decaimiento, y todos los partidos
pasados pesan igual. La enmienda está en la ficha.
