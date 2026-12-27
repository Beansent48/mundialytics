/**
 * The model API names rounds and finishes in Spanish and stored runs keep those
 * words, so an English page translates them where they are shown.
 */
const EN: Record<string, string> = {
  "Campeón": "Champion",
  "Finalista": "Runner-up",
  "Eliminado": "Knocked out",
  "Eliminado en la fase liga": "Out in the league phase",
  "Eliminado en playoff": "Out in the play-off",
  "Eliminado en octavos": "Out in the round of 16",
  "Eliminado en cuartos": "Out in the quarter-finals",
  "Eliminado en semifinales": "Out in the semi-finals",
  "Fase liga": "League phase",
  "Playoff": "Play-off",
  "Octavos": "Round of 16",
  "Cuartos": "Quarter-finals",
  "Semifinales": "Semi-finals",
  "Final": "Final",
  "Ida": "1st leg",
  "Vuelta": "2nd leg",
  "Clasificación Champions": "Champions League places",
  "Europa League": "Europa League places",
  "Mitad de tabla": "Mid-table",
  "Salvación": "Survived",
  "Descenso": "Relegated",
};

/** "Octavos · Ida" → "Round of 16 · 1st leg"; what it does not know, as it is. */
export function stageIn(locale: string, stage: string): string {
  if (locale === "es") return stage;
  return stage.split(" · ").map((part) => EN[part] ?? part.replace(/^J(\d+)$/, "MD$1")).join(" · ");
}
