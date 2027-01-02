# Anexo C. Esquemas de datos

Material para la memoria, no redacción. Las cifras de la fundación están contadas en el
fichero del PC, con partidos hasta el 3 de diciembre de 2026 (la nube va más al día); las
del registro, en la copia publicada el 2 de enero de 2027.

## 1. La fundación

`data/processed/foundation_big5_multi_season.csv`: una fila por partido de las cinco
grandes ligas. 46.449 partidos, 27 temporadas (2000/01 a 2026/27) y 39 columnas.

| Grupo | Columnas | Con dato |
|---|---|---:|
| Clave | `match_id`: única, sin partidos repetidos | 100 % |
| Cuándo y qué | `date`, `season`, `competition`, `stage`, `team_scope`, `neutral` | 100 % |
| Equipos | `home_team`, `away_team` (nombre canónico), `*_team_id`, `*_team_raw` (como viene) | 100 % |
| Resultado | `*_goals`, `*_goals_ht` (al descanso) | 100 % |
| Tiros | `*_shots`, `*_sot` (a puerta) | 88-89 % |
| Otros eventos | `*_corners`, `*_fouls`, `*_yellow_cards`, `*_red_cards` | 88-90 % |
| Goles esperados | `*_xg`, `*_npxg` (sin penaltis), `*_xg_op` (jugada), `*_xg_sp` (balón parado) | 47 %; 97 % desde 2014/15 |
| Procedencia | `source`, `source_file` | 100 % |

`*` es `home` o `away`. Partidos por liga: Premier League 9.920, LaLiga 9.909, Serie A 9.522,
Ligue 1 9.171 y Bundesliga 7.927.

**Cómo se construye.** `scripts/update_season.py` la reconstruye entera desde los CSV de
football-data, añade los goles esperados, comprueba su integridad y, si falla, recupera la
copia anterior.

## 2. El registro de predicciones

`data/processed/logs/predictions_log.csv`: una fila por pronóstico, escrita antes del partido.
146.438 filas de 1.078 cruces desde el 2 de septiembre de 2026, con 41 columnas. Lo
escribe solo la ejecución diaria de GitHub Actions, que lo publica cada día, entero y por meses
([ficha](../registro/2027-01-02-registro-por-meses.md)).

| Grupo | Columnas |
|---|---|
| Partido | `season`, `jornada`, `partido`, `fecha`, `home`, `away`, `kickoff_utc` |
| Pronóstico | `mercado`, `ambito` (total, local, visitante o jugador), `linea`, `prob`, `seleccion` |
| Trazabilidad | `logged_at`, `train_cutoff`, `model_fp` (huella del modelo), `stand_in` |
| Motor | `lambda_home`, `lambda_away`, `p_home`, `p_draw`, `p_away` |
| Recuentos esperados | diez columnas `exp_*` y diez `tp_*`: tiros, a puerta, córners, faltas y amarillas por equipo |

La trazabilidad empieza el 25 de septiembre de 2026 y cubre el 83 % de las filas. Las
anteriores solo guardan el pronóstico.

## 3. Las cuentas

PostgreSQL 17, con 17 tablas y nueve migraciones versionadas en `web/lib/db/migrations/`. El
esquema está en `web/lib/db/schema.ts` (acceso) y `app-schema.ts` (lo demás).

| Bloque | Tablas | Qué guardan |
|---|---|---|
| Acceso | `user`, `session`, `account`, `verification` | Identidad, sesiones y forma de entrar. La contraseña, solo como *hash*. La sesión no guarda IP ni navegador |
| Preferencias | `user_settings`, `user_favorites` | Idioma, tema, apodo y equipos seguidos |
| SquadLab | `squadlab_run`, `squadlab_duel`, `user_card` | Partidas, duelos y álbum |
| Progreso | `user_progress`, `xp_event`, `achievement`, `user_achievement` | Nivel, cada pago de experiencia y logros |
| Pronósticos | `pick_question`, `user_pick`, `pick_league`, `pick_league_member` | Pregunta del día, respuestas y ligas privadas |

Decisiones que puedes defender:

- **Borrar la cuenta borra todo lo suyo.** Toda tabla con datos de una persona cuelga de `user.id`
  con borrado en cascada, y un test falla si alguna clave ajena se olvida.
- **Las reglas están en la base de datos**, no solo en el código. Ejemplos: un solo reto
  diario por persona y día, y una partida terminada siempre con su resultado.
- **Una partida terminada no se vuelve a simular.** Conserva su resultado y la huella del motor.
- **La API del modelo no ve nunca las cuentas:** es anónima y sin estado.
