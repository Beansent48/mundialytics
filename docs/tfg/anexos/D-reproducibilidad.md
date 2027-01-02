# Anexo D. Reproducibilidad

Material para la memoria, no redacción. Las cifras son de la integración continua sobre
`master` (`e81d7b4`, 2 de enero de 2027), que parte siempre de una copia limpia.

## 1. Entorno

| Pieza | Versión | Dónde se fija |
|---|---|---|
| Python | 3.10 y 3.12 en los tests; 3.14 en la imagen Docker | `tests.yml`, `api/Dockerfile` |
| Librerías de Python | rangos para los tests; versiones exactas para la imagen | `requirements.txt`, `requirements-lock.txt` |
| Node | 22 | `tests.yml` |
| Librerías de la web | exactas | `web/package-lock.json` |
| PostgreSQL | 17 | `docker-compose.yml`, `tests.yml` |

## 2. Qué comprueba cada cambio

| Comprobación | Resultado | Duración |
|---|---|---:|
| Tests de Python 3.10 | 776 pasan, 135 saltados, 0 fallos | 1 min 38 s |
| Tests de Python 3.12 | 776 pasan, 135 saltados, 0 fallos | 2 min 39 s |
| Web: estilo y tipos | correcto | 48 s |
| Cuentas: migración, compilación y tests contra un PostgreSQL real | 59 pasan, 0 fallos | 1 min 3 s |
| Imágenes Docker y fichero de composición | correcto | 1 min 15 s |

**Los 135 saltados no son fallos:** necesitan los datos del proyecto, que no están en Git.
Cita siempre estas cifras y no las de tu PC, donde se saltan menos.

## 3. Lo que cualquiera puede repetir sin datos

```bash
git clone https://github.com/Beansent48/mundialytics && cd mundialytics
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt && pip install -e .
pytest tests/
git show tfg-baseline --stat                         # el punto de partida
```

También puede leer el registro de predicciones. Desde diciembre de 2026 se publica a diario, así
que la fecha de cada publicación en Git respalda que el pronóstico es anterior al partido. Antes
se subía cada varios días: para esas filas la prueba es su propia hora de escritura.

## 4. Lo que necesita los datos

| Cifra de la memoria | Comando |
|---|---|
| RPS del backtest y comparación con Bet365 | `python scripts/generate_deployed_walkforward.py` y `python scripts/benchmark_vs_bet365.py` |
| Diagrama de calibración | `python scripts/plot_calibration.py` |
| Evaluación en vivo y figuras del capítulo 8 | `python scripts/tfg/score_live_track_record.py` y `python scripts/tfg/figures.py` |
| Repaso de alineaciones | `python scripts/evaluate_lineup_pass.py` |
| Regla de reajuste | `python scripts/tfg/simulate_drift_rule.py` |
| Experimento O5 | [dosier](../03-dosier-o5.md) |

La nube los rehízo desde cero el 28 de diciembre en 2 h 4 min
([ficha](../registro/2027-01-01-cache-datos-nube.md)). Los pasos están en
`.github/workflows/daily_refresh.yml`: descarga 26 temporadas de football-data y recupera
ClubElo y Understat de la *release* `seed-data-v1`. Esa *release* tiene un problema de licencia
sin resolver ([anexo B](B-fuentes.md)).

## 5. Lo que no se puede repetir exactamente

- **Las predicciones en vivo.** Se escribieron antes de cada partido; se comprueban, no se
  vuelven a generar.
- **Los datos de terceros.** Cambian o desaparecen: Understat ya no publica y Sofascore rechaza
  las peticiones. Una descarga nueva puede no coincidir con la original.
- **Los últimos decimales** con otras versiones de las librerías.

## 6. Antes de entregar

1. Crea una etiqueta de Git con la versión entregada y cítala junto a `tfg-baseline`.
2. Actualiza las tablas 1 y 2 con la última ejecución sobre esa etiqueta.
3. Guarda una copia de los datos usados, con su fecha, aunque no la publiques.
