# Pages du site

Pages en HTML, CSS et JavaScript simples, sans outil à installer. Le serveur les envoie directement.

| Fichier | Rôle |
|---|---|
| `login.html` | page de connexion |
| `index.html` | toutes les pages de l'application |
| `styles.css` | couleurs et mise en page |
| `ui.js` | messages, fenêtres de confirmation, protection des textes affichés |
| `api-client.js` | tous les appels au serveur |
| `app.js` | menu, utilisateur connecté, actualisation |
| `controllers/` | un fichier par page |
| `index_simplified.html` | ancienne page, plus utilisée |

Pour ajouter un bouton : `<button data-act="monAction">` dans la page, puis `ACTIONS.monAction = async () => { ... }` dans le fichier de la page. Les erreurs du serveur s'affichent toutes seules.

Tout texte venant du serveur doit passer par `esc()` avant d'être mis dans la page.