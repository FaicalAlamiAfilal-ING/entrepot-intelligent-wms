# 🛠️ Workspace Utility Scripts Reference

Scripts temporaires créés pour déboguer et vérifier le système.

---

## 📋 Scripts Disponibles

### **check_db.py**
**Utilité:** Vérifier le contenu complet de la base de données

**Commande:**
```powershell
python workspace_utils/check_db.py
```

**Affiche:**
- Liste de toutes les tables
- Nombre de commandes
- Nombre et statut des bidons
- État des zones (occupancy)
- Nombre de proposals
- État des reference counters
- Liste des opérateurs

**Utilisation:** Après un reset de DB ou pour vérifier l'intégrité des données

---

### **check_nc_details.py**
**Utilité:** Vérifier spécifiquement les non-conformes (NC)

**Commande:**
```powershell
python workspace_utils/check_nc_details.py
```

**Affiche:**
- Nombre de NC (est_conforme=0)
- Détails de chaque NC (zone, statut)
- Tous les statuts disponibles et leur count
- Tous les bidons avec détails

**Utilisation:** Déboguer l'affichage des non-conformes dans le dashboard

---

### **check_non_conformes.py**
**Utilité:** Check rapide des non-conformes en Z07

**Commande:**
```powershell
python workspace_utils/check_non_conformes.py
```

**Affiche:**
- Nombre de NC en Z07
- Nombre de bidons par zone
- Total de bidons

**Utilisation:** Vérifier rapidement le placement des NC

---

## 🔍 Quand utiliser chaque script

| Problème | Script | Commande |
|----------|--------|----------|
| "Pourquoi le dashboard ne montre rien?" | check_db.py | `python workspace_utils/check_db.py` |
| "Les NC ne s'affichent pas?" | check_nc_details.py | `python workspace_utils/check_nc_details.py` |
| "Combien de NC en Z07?" | check_non_conformes.py | `python workspace_utils/check_non_conformes.py` |
| Vérifier tout après reset | check_db.py | `python workspace_utils/check_db.py` |

---

## 🧹 Nettoyage

Ces scripts peuvent être supprimés après déploiement en production. Ils sont utiles uniquement pour le développement.

---

**Créé:** 16 décembre 2025
