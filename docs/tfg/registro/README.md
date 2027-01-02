# Registro de trabajo del TFG

Una ficha por pieza de trabajo, desde el corte (`a9c90c8` / tag `tfg-baseline`,
2026-10-20) en adelante. El anexo A de la memoria se genera desde aquí, así que una ficha que no
se escribe es trabajo que no se podrá defender.

## La regla

Toda pieza de trabajo del TFG deja **dos rastros**, en el mismo PR:

1. Una entrada en `CHANGELOG.md`, como siempre.
2. Una ficha en este directorio, con nombre `AAAA-MM-DD-slug.md`, copiada de
   [`PLANTILLA.md`](PLANTILLA.md).

Una pieza de trabajo es cualquier cosa que acabe en un commit con intención
propia: un experimento, una corrección con medición, un componente nuevo, un
incidente y su guardarraíl. No hace falta ficha para un cambio de redacción ni
para una actualización de datos rutinaria.

## Lo que no es negociable

- **La cifra se obtiene ejecutando.** Nunca de memoria, nunca de una nota previa,
  nunca copiada de otra ficha. Si no se ha ejecutado, la ficha dice «sin medir».
- **Los negativos se registran igual que los positivos**, con la misma extensión
  y el mismo formato. Son el resultado, no un hueco.
- **El criterio de éxito se escribe antes de ejecutar.** Rellenar «hipótesis» y
  «criterio de éxito» después de ver el resultado invalida el experimento, y en
  una defensa se nota.
- **Toda cifra lleva su contexto**: dentro o fuera de muestra, folds que mejoran
  sobre el total, y contra qué línea base.
- **Los commits se citan por hash corto**, para que cualquiera reconstruya la
  pieza.

## Por qué así

El proyecto ya se llevó un susto por fiarse de las notas en lugar de verificar
ejecutando: en la auditoría de septiembre, «esto está roto» resultó falso en diez
de once casos, y aparecieron tres bugs vivos que ninguna nota mencionaba. El
registro existe para que la memoria no herede ese problema.

## Índice

| Fecha | Ficha | Veredicto |
|---|---|---|
| 2026-10-21 | [Arranque en frío](2026-10-21-arranque-en-frio.md) | desplegado |
| 2026-11-03 | [Dockerización: el sitio como una pila de compose](2026-11-03-dockerizacion-despliegue.md) | desplegado en local |
| 2026-11-03 | [Liquidación de predicciones y su auditoría](2026-11-03-liquidacion-predicciones.md) | desplegado |
| 2026-11-04 | [Siete hallazgos anotados y no corregidos](2026-11-04-hallazgos-sin-arreglar.md) | corregidos el 2026-11-11 (`ed1fcd6`) |
| 2026-11-11 | [Evaluación en vivo 2026/27 por era de modelo](2026-11-11-track-record-eras.md) | actualizada el 2026-12-25; un criterio de tres no se cumple |
| 2026-11-11 | [Dos defectos silenciosos: el memo que cacheaba su fallo](2026-11-11-memo-que-cachea-su-fallo.md) | arreglos desplegados; lectura y tests completados el 2027-01-02 |
| 2026-11-24 | [Ampliación de líneas de goles](2026-11-24-lineas-goles-ampliadas.md) | desplegado |
| 2026-12-25 | [Cuentas: dependencias, logros y privacidad](2026-12-25-cuentas-logros-privacidad.md) | verificado en local |
| 2026-12-25 | [Modo liga y Monte Carlo de SquadLab](2026-12-25-modo-liga-montecarlo.md) | verificado en local |
| 2026-12-25 | [Tests de la web en la integración continua y repaso del modo liga](2026-12-25-ci-web-modo-liga.md) | reproducido en local |
| 2026-12-26 | [O5: pre-registro de los experimentos de mejora](2026-12-26-o5-preregistro.md) | registrado |
| 2026-12-26 | [O5: resultados de las tres hipótesis](2026-12-26-o5-resultados.md) | A rechazada; B pendiente de confirmar; C no ejecutable |
| 2026-12-26 | [O5-B: validación con datos no vistos](2026-12-26-o5-validacion-b.md) | cumple en segundas divisiones; no concluye en 2026/27 |
| 2026-12-26 | [Juegos diarios: pronósticos, reto y ligas privadas](2026-12-26-juegos-diarios.md) | verificado en local |
| 2026-12-26 | [SquadLab: cartas especiales, modificadores y duelos](2026-12-26-squadlab-duelos.md) | verificado en local |
| 2026-12-27 | [Avisos de experiencia, logros y clasificación general](2026-12-27-avisos-clasificacion.md) | verificado en local |
| 2026-12-27 | [Auditoría de la web: camino del usuario y accesibilidad](2026-12-27-auditoria-web.md) | verificado en local |
| 2026-12-27 | [Criterio de reajuste y alertas de la deriva](2026-12-27-criterio-reajuste.md) | primera versión rechazada, segunda adoptada |
| 2026-12-27 | [Anexos B y G, y figuras de la evaluación en vivo](2026-12-27-anexos-figuras.md) | material listo |
| 2026-12-27 | [El repaso de alineaciones no llegaba a los partidos](2026-12-27-guardia-alineaciones.md) | corregido; 11 de 11 en los primeros días |
| 2026-12-27 | [Por qué se quedan cortos los tiros de jugador](2026-12-27-diagnostico-tiros-jugador.md) | causa encontrada, sin cambios |
| 2026-12-27 | [Dos correcciones para los tiros de jugador](2026-12-27-experimento-tiros-jugador.md) | cumple; pendiente de confirmar, sin desplegar |
| 2026-12-28 | [Los eventos europeos no se evaluaban](2026-12-28-evaluacion-europa.md) | corregido |
| 2026-12-28 | [Nivel propio para los tiros y córners europeos](2026-12-28-nivel-eventos-europa.md) | candidato en tiros a puerta; tiros y córners, rechazados |
| 2027-01-01 | [Experimentos pendientes: eventos y recalibración](2027-01-01-experimentos-pendientes.md) | mezcla de amarillas europeas confirmada sin fuga; el resto, rechazado |
| 2027-01-01 | [La nube perdió su copia de los datos](2027-01-01-cache-datos-nube.md) | corregido |
| 2027-01-01 | [El árbitro nunca llegaba a los pronósticos](2027-01-01-arbitro-premier.md) | el árbitro informa, pero el modelo lo usaba mal; sin conectar, faltas candidato |
| 2027-01-01 | [El xG en los córners, revisado](2027-01-01-xg-corners.md) | sin efecto medible; sigue desplegado |
| 2027-01-01 | [Las alineaciones, medidas en pronósticos reales](2027-01-01-alineaciones-en-vivo.md) | apoyan la mejora; crece con las ausencias |
| 2027-01-02 | [Documentación al día y anexos C y D](2027-01-02-documentacion-al-dia.md) | material listo |
| 2027-01-02 | [El registro de pronósticos, también por meses](2027-01-02-registro-por-meses.md) | probado en local; falta verlo en GitHub |
| 2027-01-02 | [Partidos sin temporada, y la web caída mientras se reajusta](2027-01-02-temporada-perdida.md) | desplegado en local el mismo día |
| 2027-01-02 | [Lo que la web decía del modelo y no era cierto](2027-01-02-web-dice-la-verdad.md) | corregido |
| 2027-01-02 | [Dos experimentos que cambiaban de referencia](2027-01-02-constantes-experimentos.md) | corregido, sin cambio en las cifras |
| 2027-01-02 | [El nivel de goles que se medía a sí mismo](2027-01-02-nivel-que-se-media-a-si-mismo.md) | cumple el criterio (5/6); desplegado en local, falta verlo en la nube |
| 2027-01-02 | [Vigilancia de los datos](2027-01-02-vigilancia-de-datos.md) | probado en local; falta verlo en la nube |
| 2027-01-02 | [Las cartas prime se eligen a ojo, y cada carta conserva su identificador](2027-01-02-primes-a-ojo.md) | corregido; falta desplegarlo |

Mantén la tabla al día: es el borrador del anexo A.
