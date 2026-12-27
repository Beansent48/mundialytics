# Anexo B. Inventario de fuentes

Material para la memoria, no redacción. Cobertura contada en los ficheros del PC el
27 de diciembre de 2026 (la nube va más al día). Las condiciones de uso se
consultaron ese mismo día en el sitio que se cita; «no localizada» significa que no
aparece en las páginas consultadas, no que no exista.

## Fuentes que alimentan el sistema

| Fuente | Qué aporta | Cobertura en disco | Condiciones de uso | Estado |
|---|---|---|---|---|
| football-data.co.uk | Resultados, tiros, córners, faltas, tarjetas y cierre de Bet365 (la referencia) | 46.449 partidos de cinco ligas, 2000/01 a hoy | No localizada en `data.php` ni en `disclaimer.php` | Activa, diaria |
| ESPN (JSON público) | Calendario, alineaciones, estadísticas por jugador, árbitros y comentario del partido | Temporada 2026/27 y Europa; árbitros desde agosto de 2021 (9.556 partidos) | API sin documentar; condiciones no comprobadas | Activa, diaria. Es el eje del sistema |
| Understat | xG por tiro, partido y jugador | 21.269 partidos y 534.537 tiros, 2014/15 a mayo de 2026 | No localizada en la portada | Sin datos nuevos desde el 24-05-2026; se usa el histórico |
| xG propio desde el comentario de ESPN | xG de la temporada en curso | 653 partidos hasta el 06-12-2026 | Derivado de ESPN | Activa, diaria |
| Sofascore | xG de las primeras jornadas de 2026/27 | 250 partidos, 15-08 a 20-09-2026 | No comprobada | Rechaza las peticiones (403) desde el 26-09-2026; fichero congelado |
| ClubElo | Fuerza de los clubes europeos | 220 históricos de club | No localizada en la portada | La API no responde; se prolonga con un Elo local |
| FBref, vía Kaggle | Estadísticas avanzadas de jugador, 2023/24 a 2025/26 | 3 temporadas | 2024/25 y 2025/26: MIT declarada. 2023/24: «Unknown» | Histórica |
| FBref, directa | Estadísticas de jugador de la temporada | 15.734 filas de 2026/27 | Página de condiciones no accesible (403) | Semanal, segunda fuente, puede fallar |
| Transfermarkt, vía Kaggle (`player-scores`) | Valor de mercado de los jugadores | 656.301 valoraciones, 2000 a 12-06-2026 | CC0 declarada en Kaggle | Es la que usa la nube |
| Transfermarkt, directa | Los mismos valores, al día | Lectura semanal desde el PC | **Su licencia prohíbe los usos de IA** | Revisar, ver abajo |
| fixturedownload.com | Calendario y resultados europeos | Champions y Europa League desde 2021, Conference desde 2024 | No comprobada | Cayó en otoño; el 27-12 vuelve a responder |

## Fuentes de experimentos o históricas

| Fuente | Para qué se usó | Condiciones de uso |
|---|---|---|
| StatsBomb Open Data | Eventos y xG de 3.961 partidos | Pide citar a StatsBomb y usar su logotipo al publicar análisis |
| Wyscout 2017/18 (figshare) | Eventos de cinco ligas, un estudio puntual | La API de figshare no la declara; comprobar en el artículo de los autores |
| `martj42/international_results` | 49.477 partidos de selecciones, 1872 a 2026 | CC0 1.0 |

## Cuatro cosas que resolver antes de entregar

1. **Transfermarkt directa.** El código dice que `robots.txt` permite esas páginas,
   pero la licencia del sitio prohíbe los usos de IA. La nube ya trabaja solo con
   el volcado CC0 de Kaggle, así que prescindir de la lectura directa es posible;
   falta medir cuánto cuesta. Consúltalo con tu tutor.
2. **Datos de terceros publicados.** El repositorio es público y su *release*
   `seed-data-v1` contiene los históricos de Understat (47 MB) y de ClubElo (10 MB),
   sin una licencia localizada que permita redistribuirlos. Lo descarga la nube
   solo cuando pierde su caché.
3. **Licencias declaradas en Kaggle.** MIT o CC0 es lo que afirma quien subió el
   fichero, no FBref ni Transfermarkt.
4. **Cita cada fuente con su fecha de consulta.** Varias han cambiado o caído
   durante el proyecto, y eso es material del apartado 5.2.
