# TP-Livre — Loup Solitaire (Flask)

## Lancer en local

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
source .venv/bin/activate
pip install -r requirements.txt

export FLASK_APP=app:create_app      # Windows: $env:FLASK_APP="app:create_app"
flask run
```

## Chemins

- `assets/` et `inputs/` peuvent être **dans** `TP-Livre/` ou comme **dossiers voisins** (détectés automatiquement).
- Images/illustrations servies par `/aon/<path>` ; réécriture automatique des `src`/`href` dans le HTML.
- Couvertures via `/cover/<lang>/<code>` avec priorité `assets/.../images-<lang>/jpeg/{fw|gs|lw}/{code}/cover.*` + fallbacks.

## Base de données

- SQLite : `instance/books.db` (créée automatiquement).
- Réinitialiser (optionnel) :

```bash
python reset_db.py
python import_xml.py en
python import_xml.py es
```

## Fonctionnalités

- Accueil **5 colonnes** avec **couvertures** correctes (heuristique langue+séries).
- Affiche **aussi** les livres non jouables, **grisés** avec badge « Non jouable ».
- Page **title** si disponible.
- Images **contenues** (max-width 100%), SVG pris en charge, pas de débordement.
- Choix **inline** (plus de liste doublée), suppression des `<hr>` parasites.
- Tirage **🎲 0–9** **uniquement** quand le texte l’exige (heuristique FR/EN/ES).
- MVP **Héros** : `/new-game`, `/hero`.

## Debug utile

- Tester une cover : `GET /debug/cover/<lang>/<code>` renvoie le chemin trouvé et les racines scannées.
- Tester une illustration dans une section : ouvrir l'onglet _Network_, on doit voir des requêtes `/aon/...`.
