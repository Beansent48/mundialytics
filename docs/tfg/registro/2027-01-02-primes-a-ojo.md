# Las cartas prime se eligen a ojo, y cada carta conserva su identificador

- **Fecha:** 2027-01-02
- **Tipo:** corrección y decisión de diseño
- **Versión:** sin versión
- **Commits:** los de este PR
- **Capítulo de la memoria:** SquadLab
- **Veredicto:** corregido; falta desplegarlo y reconstruir las cartas

## Contexto

Al ensayar la reconstrucción de las cartas del lunes, siete prime del Lyon
desaparecían, entre ellas Lacazette 16/17.

## Hipótesis u objetivo

Saber por qué, y que el mazo de prime no dependa de los resultados de esta semana.

## Criterio de éxito

Puesto por escrito después de cambiar el código:

- salen las prime de la lista y ninguna otra;
- las cartas que no son prime no cambian;
- una carta conserva su identificador entre reconstrucciones.

## Datos y diseño

Construcciones en archivos temporales con los datos del 2 de enero de 2027. Pruebas
en `tests/test_squadlab_primes.py`.

## Resultado

**La causa.** Una prime exigía un club con 1.720 de Elo, pero se miraba el Elo de hoy
y no el de la temporada de la carta. El Lyon había bajado a 1.716,8. Subiendo solo
ese valor a 1.721 no se perdía ninguna de las siete.

**La decisión.** El usuario prefirió elegirlas a ojo. `data/curated/prime_seasons.csv`
dice qué temporadas son prime; los datos siguen poniendo la media.

| | Antes | Después |
|---|---|---|
| Prime medidas | 123 | 71 |
| Prime puestas a mano | 37 | 37 |
| Otras cartas que cambian por esto | | 0 de 5.324 |

**Los identificadores.** El de cada carta era su número de fila, y una
reconstrucción los movía casi todos. El archivo de nacionalidad, altura y pie iba por
ese número: de 5.093 cartas comprobables, 109 mostraban los datos de su jugador.
Ahora el identificador sale de tipo, jugador, club y temporada, y esos datos se
buscan por el identificador de ESPN del jugador: los tienen 5.128 de 5.671 cartas.

La API vuelve a leer las cartas y sus ritmos cuando un refresco los reescribe. Antes
los guardaba hasta reiniciarse, cada uno por su lado.

## Veredicto

Corregido. Los tres criterios se cumplen.

## Qué quedó fuera

- **Los jugadores que no están en una plantilla actual no muestran altura ni
  nacionalidad** (Lacazette, los iconos). Antes mostraban las de otro.
- **Los borradores guardados con números antiguos** no encuentran su carta tras la
  primera reconstrucción. Ya pasaba en cada una; deja de pasar a partir de esta.
- No se midió si el reparto por posiciones cambia la dificultad del draft.

## Trampas encontradas

- El comentario del código decía «el club que tenía esa temporada». El código no.
- Un archivo atado a un número de fila no falla nunca: enseña los datos de otro.
