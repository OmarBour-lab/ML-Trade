from src.parametres import RACINE


def lire(nom):
    lignes = (RACINE / nom).read_text(encoding="utf-8").splitlines()
    paquets = [l.split("#")[0].strip() for l in lignes]
    return dict(p.split("==") for p in paquets if p)


def test_requirements_api_aligne_sur_requirements():
    """L'image de l'API utilise exactement les versions du projet, toutes figées en ==."""
    projet, api = lire("requirements.txt"), lire("requirements-api.txt")
    assert api.items() <= projet.items()
