# Dosier del capítulo 9: el experimento de mejora (O5)

Material para redactar, no texto de la memoria. Toda cifra sale de los ficheros JSON de
`scripts/o5/`. Situación a 2026-12-26: **A rechazada, B respaldada por una validación externa y
pendiente de su confirmación, C no ejecutable.**

## 1. Lo que se puede afirmar y lo que no

| Se puede afirmar | Dónde se apoya |
|---|---|
| Descontar los partidos con expulsión no mejora el 1X2 | 10.403 partidos; el intervalo excluye la mejora mínima exigida |
| La fuerza dinámica mejora la estimación de la fuerza de los equipos en ligas donde nunca se había probado | 12.330 partidos de segunda, criterio fijado antes, 6 de 6 temporadas |
| En la validación externa, olvidar explica parte de la ganancia y la estructura dinámica añade el resto | B mejora a la vida media de 730 días en 6 de 6 temporadas |
| El motor servido no descuenta los partidos antiguos | `ad_time_decay` vale `None` |

| No se puede afirmar todavía | Por qué |
|---|---|
| Que B mejore el motor completo | en la historia mejora, pero ya se había visto en parte; en 2026/27 no concluye |
| Que la mejora sea de 0,005 | esa cifra es de la capa de fuerza sola en segunda; en el motor completo fue 0,0008 |
| Que haya que desplegarla | depende de la fase confirmatoria |

## 2. Cronología verificable

| Commit | Qué fija |
|---|---|
| `9e7590c` | hipótesis, criterio y diseño, antes de ejecutar A |
| `a5c3c8b` | configuración de B: paso 0,02, sin retroceso |
| `2ed1085` | enmienda: el peso de A no llegaba al ajuste |
| `2192b27` | vida media de 730 días como hipótesis secundaria |
| `91315a4` | resultados de A y resultado histórico de B |
| `8fa2a51` | registro de la validación externa, antes de ejecutarla |

Son fechas de commits locales. Ganan valor como prueba cuando la rama está en GitHub.

## 3. Método de B

Goles esperados, con ataque y defensa por equipo y nivel y ventaja de campo por liga:

    log λ_local     = μ + h + ataque_local − defensa_visitante
    log λ_visitante = μ     + ataque_visitante − defensa_local

- **Motor desplegado:** estima todo por máxima verosimilitud, con el mismo peso para cada
  partido pasado.
- **B:** tras cada partido corrige el estado con el error cometido. Es un paso de gradiente
  de la verosimilitud de Poisson:

      ataque_local      += k · (goles_local − λ_local)
      defensa_visitante −= k · (goles_local − λ_local)

  y lo simétrico para el otro equipo. `k` = 0,02. Los estados se recentran por liga y el nivel y la
  ventaja de campo se filtran con un paso de 0,002.
- `k` se eligió entre ocho combinaciones por log loss en 2017/18 a 2019/20, fuera de las
  temporadas de evaluación.
- El resto de la cadena es idéntico: xG (60 % de los goles esperados), escala, valor de
  plantilla y conversión a probabilidades.
- **Bibliografía:** modelos de Poisson dinámicos (Rue y Salvesen; Crowder y otros; Koopman y Lit),
  Dixon y Coles, y el RPS. Comprobada en [04-bibliografia](04-bibliografia.md).

## 4. Resultados

### 4.1 Historia de las cinco grandes ligas

![Resultado histórico](figuras/o5-1-historico.png)

| Brazo | Diferencia de RPS | Intervalo al 95 % | Temporadas | Carácter |
|---|---|---|---|---|
| A. Expulsiones | +0,00003 | −0,00002 a +0,00008 | 1/6 | registrado |
| Vida media de 730 días | −0,00046 | −0,00072 a −0,00020 | 6/6 | exploratorio |
| B. Fuerza dinámica | −0,00078 | −0,00125 a −0,00030 | 6/6 | exploratorio |

### 4.2 Validación en partidos no vistos

![Validación](figuras/o5-2-validacion.png)

| Prueba | Comparación | Diferencia de RPS | Intervalo al 95 % | Grupos que mejoran |
|---|---|---|---|---|
| V1. Segundas divisiones, 12.330 | B − desplegado | −0,00518 | −0,00674 a −0,00365 | 6/6 temporadas, 5/5 ligas |
| | 730 días − desplegado | −0,00312 | −0,00390 a −0,00237 | 6/6 temporadas |
| | B − 730 días | −0,00207 | −0,00323 a −0,00094 | 6/6 temporadas |
| V2. 2026/27 jugado, 608 | B − desplegado | −0,00002 | −0,00213 a +0,00188 | 2/5 ligas |
| | 730 días − desplegado | −0,00035 | −0,00167 a +0,00102 | 3/5 ligas |

- **V1 cumple las cuatro condiciones.** El más/menos de 2,5 goles también mejora: −0,01163 de log loss.
- **V2 no concluye**, como se advirtió al registrarla. No apoya a B ni la contradice.
- V1 y el histórico no son comparables en tamaño: en segunda no hay xG ni valor de plantilla
  que compensen, y la capa de fuerza decide sola.

### 4.3 De dónde sale la ganancia (exploratorio)

![Ganancia según el cambio del club](figuras/o5-3-cambio.png)

Los partidos se ordenan por el club que más se aparta de su propia historia: diferencia de
goles de sus 38 últimos partidos frente a la de todos los anteriores. En el cuarto que más ha
cambiado la ganancia es −0,00197 (−0,00331 a −0,00062); en los otros tres el intervalo incluye el
cero. Encaja con la explicación: un promedio de muchos años falla donde el club ya es otro.

Por ligas, solo en la Premier League el intervalo excluye el cero (−0,00216). Son cinco cortes
sin corregir por comparaciones múltiples: es una pista, no un resultado.

![Sensibilidad al paso](figuras/o5-4-paso.png)

Entre 0,01 y 0,03 la ganancia va de −0,00068 a −0,00078: no depende de acertar el paso.

## 5. Amenazas a la validez

- **Resultados vistos antes.** Un guion de noviembre ya había comparado B en cinco de las seis
  temporadas. Por eso el histórico se declara exploratorio.
- **Varias miradas.** Se han comparado cuatro brazos y dos validaciones. Solo A y V1 tenían
  criterio previo y principal.
- **V1 cambia de población.** Prueba la idea, no el motor completo ni las ligas que se sirven.
- **Línea base.** Empieza en 2014; producción usa datos desde 2000. En el 1X2 la diferencia medida es
  −0,00002, sin efecto.
- **Nivel de goles de mercado.** No está en ningún brazo. Al desplegarse no movió el 1X2, pero
  sí los mercados de goles.
- **Valor de plantilla en V2.** Faltan esos datos entre el 17 de agosto y el 28 de septiembre de
  2026. En la primera ejecución el arnés solo admitía valores de 10 días y cubrió el 59,7 % de los
  partidos. Con el límite del motor, 120 días, cubre el 96,5 % y B da −0,00011 (−0,00216 a +0,00176).
  Tampoco concluye.

## 6. Fase confirmatoria: qué hacer al acabar la liga

Criterio en la [ficha de pre-registro](registro/2026-12-26-o5-preregistro.md). Una sola vez, con
los datos de resultados, xG y valor de plantilla al día. El guion se niega a puntuar antes del 30 de
junio de 2027. Se usa el límite de 120 días, fijado hoy.

    python scripts/o5/refit_ad.py 2026-2027 base big5_2627
    python scripts/o5/refit_ad.py 2026-2027 hl730 big5_2627
    python scripts/o5/components.py
    python scripts/o5/dynamic.py 0.02 0 big5_2627
    python scripts/o5/validate.py big5_2627 2026-12-28 2027-06-30

Con unos 1.140 partidos solo se detectan mejoras de unos 0,002, y la esperada es 0,0008. **Lo más
probable es «no concluyente»**, y conviene decirlo en la memoria antes de conocerlo. Si la
entrega es anterior, el capítulo se cierra con la validación externa y la confirmación
queda como trabajo futuro.

## 7. Preguntas que puede hacer el tribunal

| Pregunta | Dónde está la respuesta |
|---|---|
| ¿Por qué no se despliega si mejora en 6 de 6? | sección 5, resultados vistos antes, y regla de despliegue |
| ¿No es solo que olvida partidos viejos? | sección 4.2, comparación con 730 días |
| ¿Cómo se sabe que no mira al futuro? | `tests/test_o5_dynamic_strength.py`: cambiar resultados futuros no altera ninguna predicción anterior |
| ¿Por qué segundas divisiones? | son los partidos disponibles que nunca se habían usado con esta idea |
| ¿Qué aporta A si falló? | un nulo preciso, y descubrió que el motor no tenía decaimiento |
| ¿Por qué RPS? | ordena local, empate y visitante, y castiga más el error lejano |
| ¿Por qué no se hizo C? | la fuente prohíbe los usos de IA |

## 8. Reproducir

Los datos no están en git. Con ellos en disco, los comandos están en la cabecera de cada guion:
`refit_ad.py`, `dynamic.py`, `components.py`, `score.py`, `validate.py`, `explain.py` y `figures.py`.
