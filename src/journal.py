"""Journal des prédictions de l'API, pour la surveillance (Evidently).

Une ligne JSON par appel, un fichier par jour (UTC) : `predictions_AAAA-MM-JJ.jsonl`.
Aucune donnée personnelle : ni adresse IP, ni graine de partie.
"""
import json
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


class Journal:
    def __init__(self, dossier):
        self.dossier = Path(dossier)
        self.verrou = threading.Lock()  # FastAPI sert les routes synchrones dans plusieurs threads

    def ecrire(self, route, contenu):
        maintenant = datetime.now(timezone.utc)
        ligne = json.dumps({"horodatage": maintenant.isoformat(timespec="seconds"), "route": route, **contenu},
                           ensure_ascii=False)
        with self.verrou:
            self.dossier.mkdir(parents=True, exist_ok=True)
            with open(self.dossier / f"predictions_{maintenant.date()}.jsonl", "a", encoding="utf-8") as f:
                f.write(ligne + "\n")


def lire_journal(dossier, jours, aujourd_hui=None):
    """Lignes des `jours` derniers jours (aujourd'hui compris)."""
    aujourd_hui = aujourd_hui or datetime.now(timezone.utc).date()
    lignes = []
    for chemin in sorted(Path(dossier).glob("predictions_*.jsonl")):
        jour = date.fromisoformat(chemin.stem.removeprefix("predictions_"))
        if aujourd_hui - timedelta(days=jours) < jour <= aujourd_hui:
            lignes += [json.loads(l) for l in chemin.read_text(encoding="utf-8").splitlines() if l]
    return lignes
