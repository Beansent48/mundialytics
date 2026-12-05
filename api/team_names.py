"""How a club key is shown on the site.

The data keys clubs by football-data's short names ("ath madrid", "espanol",
"nott m forest"), and the API used to show them with str.title(): "Ath Madrid",
"Espanol", "Fc Koln", "Rb Leipzig", "Alaves". Display only -- slugs, lookups and
every join keep the key.
"""
from __future__ import annotations

DISPLAY = {
    # LaLiga
    "alaves": "Alavés",
    "almeria": "Almería",
    "ath bilbao": "Athletic Club",
    "ath madrid": "Atlético Madrid",
    "betis": "Real Betis",
    "cadiz": "Cádiz",
    "celta": "Celta Vigo",
    "cordoba": "Córdoba",
    "espanol": "Espanyol",
    "la coruna": "Deportivo La Coruña",
    "leganes": "Leganés",
    "malaga": "Málaga",
    "santander": "Racing Santander",
    "sociedad": "Real Sociedad",
    "sp gijon": "Sporting Gijón",
    "vallecano": "Rayo Vallecano",
    # Premier League
    "nott m forest": "Nottingham Forest",
    "qpr": "QPR",
    "west brom": "West Brom",
    # Bundesliga
    "ein frankfurt": "Eintracht Frankfurt",
    "fc koln": "1. FC Köln",
    "fortuna dusseldorf": "Fortuna Düsseldorf",
    "greuther furth": "Greuther Fürth",
    "m gladbach": "Mönchengladbach",
    "nurnberg": "Nürnberg",
    "rb leipzig": "RB Leipzig",
    # Serie A
    "spal": "SPAL",
    "verona": "Hellas Verona",
    # Ligue 1
    "nimes": "Nîmes",
    "paris fc": "Paris FC",
    "paris sg": "Paris SG",
    "st etienne": "Saint-Étienne",
}


def display_team(key) -> str:
    """The club's name for a page; the key itself is never changed."""
    k = str(key or "").strip()
    return DISPLAY.get(k.lower(), k.title())
