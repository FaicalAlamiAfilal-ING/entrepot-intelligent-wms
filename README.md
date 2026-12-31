# PIQ WMS v2 — Entrepôt intelligent

Application web qui suit des bidons d'huile d'olive de 30 kg dans un entrepôt, de la commande jusqu'à la sortie vers l'atelier. Projet académique de génie industriel, module IoT.

![Tableau de bord](docs/images/tableau.jpg)

[Essayer la démonstration en ligne](https://faicalalami.pages.dev/entrepot)

## Ce qui est réel et ce qui est simulé

- **Réel** : le site, la base de données, les règles de gestion, les fichiers Excel et les QR codes.
- **Simulé** : le fournisseur, la balance et les capteurs (température, humidité, lumière). Aucun appareil n'est branché.
- **« Intelligent »** veut dire que l'application applique des règles précises pour proposer une décision. Il n'y a pas d'apprentissage automatique.
- **Pas de lien avec Odoo** : l'application marche seule.

## Le parcours d'un bidon

1. **Réception** : on crée un bon de commande (BC). La quantité est arrondie au bidon entier supérieur.
2. **Livraison** : le fournisseur simulé renvoie un bon de livraison (BL). L'application compare les dates et le nombre de bidons.
3. **Pesée** : un bidon est accepté entre 29,25 et 30,75 kg (± 2,5 %). Une personne peut changer la décision en écrivant une raison.
4. **Placement** : l'application propose la zone la plus proche de la sortie qui a de la place. Si une zone ne suffit pas, elle partage entre plusieurs. Chaque bidon rangé reçoit un QR code : un téléphone qui le scanne ouvre la fiche du bidon.
5. **Zone rouge (Z07)** : les bidons refusés y attendent leur retour au fournisseur.
6. **Surveillance** : une mesure hors limites crée une alerte. On peut déplacer les bidons ou clôturer l'alerte.
7. **Sortie** : les bidons les plus anciens partent en premier (règle FIFO), en trois étapes : à sortir, en préparation, sorti.
8. **Dommages** : un bidon abîmé est signalé et sa place est libérée.

| Mesure | Limites |
|---|---|
| Température | 18 à 23 °C |
| Humidité | 45 à 55 % |
| Lumière | 300 à 700 lux |

Trop de lumière : les bidons vont en zone temporaire Z00 pendant 3 minutes, avec 2 prolongations d'une minute au maximum.

Les schémas sont dans [docs/schemas.md](docs/schemas.md).

| Placement | Surveillance |
|---|---|
| ![Placement](docs/images/placement.jpg) | ![Surveillance](docs/images/surveillance.jpg) |
| **Pesée** | **Sortie** |
| ![Pesée](docs/images/pesee.jpg) | ![Sortie](docs/images/sortie.jpg) |

## Installer (une seule fois)

Il faut Python 3.13. Dans PowerShell, depuis le dossier du projet :

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Lancer

```powershell
.venv\Scripts\python.exe launch_wms.py
```

Cliquer sur « Démarrer le Serveur ». Au premier démarrage, l'application crée la base, les zones et les comptes, puis propose d'ajouter des données de démonstration. Le navigateur s'ouvre sur http://127.0.0.1:8000.

Sans la fenêtre : `.\Start-Server.ps1` (Ctrl+C pour arrêter).

## Comptes de démonstration

| Utilisateur | Rôle | Peut agir sur |
|---|---|---|
| `admin` | Administration | tout |
| `warehouse` | Entrepôt | pesée, placement, surveillance, sortie, dommages |
| `purchasing` | Achats | commandes et livraisons |

Tous les comptes peuvent consulter toutes les pages. Les mots de passe de démonstration sont dans `scripts/seed_operators_with_passwords.py`. Ils sont faits pour un essai sur son propre ordinateur : les changer avant tout autre usage.

## Données de démonstration

```powershell
.venv\Scripts\python.exe scripts\reset_environment.py --demo
```

Cette commande **efface toute la base**, puis la remplit avec 8 commandes. Arrêter le serveur avant.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest
```

Les tests vérifient les règles, le parcours complet, les droits de chaque rôle et l'accord entre les pages et le serveur. Ils utilisent une base à part.

## Organisation du code

| Dossier | Contenu |
|---|---|
| `src/domain` | les règles de l'entrepôt (tolérance, choix de zone, FIFO) |
| `src/application` | les actions : créer un BC, peser, ranger, sortir |
| `src/infrastructure` | base de données, Excel, QR codes, connexion, capteurs simulés |
| `src/presentation` | adresses du serveur (`api`) et pages du site (`frontend`) |
| `scripts` | comptes, remise à zéro, démonstration |
| `tests` | tests automatiques |

La liste des adresses du serveur est visible sur http://127.0.0.1:8000/api-docs.

## Réglages

Ils sont facultatifs : copier `.env.example` sous le nom `.env`. Chaque réglage y est expliqué.
