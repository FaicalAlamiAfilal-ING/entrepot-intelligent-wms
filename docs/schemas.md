# Schémas du projet

## 1. Le parcours d'un bidon

```mermaid
flowchart TD
    BC["Bon de commande (BC)"] --> F["Fournisseur simulé"]
    F --> BL["Bon de livraison (BL)<br/>comparaison dates et quantités"]
    BL --> P{"Pesée<br/>entre 29,25 et 30,75 kg ?"}
    P -- Oui --> Z["Zone proposée<br/>la plus proche de la sortie"]
    P -- Non --> R["Zone rouge Z07"]
    R --> RF["Retour au fournisseur"]
    Z --> S["En stock, zones Z01 à Z06"]
    S --> K1["À sortir<br/>les plus anciens d'abord"]
    K1 --> K2["En préparation"]
    K2 --> K3["Sorti vers l'atelier"]
    S --> D["Endommagé<br/>place libérée"]
```

## 2. Le choix de la zone

Chaque zone a 100 places.

```mermaid
flowchart LR
    L["Loin<br/>Z01, Z04"] --- M["Milieu<br/>Z02, Z05"] --- D["Près de la sortie<br/>Z03, Z06"] --> E(["Sortie"])
```

```mermaid
flowchart TD
    A["Bidons acceptés d'une livraison"] --> B{"Une zone a assez de place ?"}
    B -- Oui --> C["Proposer la plus proche de la sortie"]
    B -- Non --> E{"Assez de place au total ?"}
    E -- Oui --> F["Partager entre plusieurs zones"]
    E -- Non --> G["Refuser : il faut d'abord sortir des bidons"]
```

## 3. La surveillance (capteurs simulés)

```mermaid
flowchart TD
    C["Capteurs simulés<br/>température, humidité, lumière"] --> V{"Dans les limites ?"}
    V -- Oui --> H["Mesure gardée dans l'historique"]
    V -- Non --> A["Alerte"]
    A --> Q1["Déplacer les bidons<br/>vers une zone sans alerte"]
    A --> Q2["Clôturer avec une note"]
    L["Simulation « trop de lumière »"] --> T["Zone temporaire Z00<br/>3 min + 2 fois 1 min"]
    T --> O["Retour en zone d'origine"]
    Q1 --> X["Alerte clôturée"]
    Q2 --> X
    O --> X
```

## 4. L'organisation du logiciel

Chaque couche a un seul travail : on peut changer les pages sans toucher aux règles.

```mermaid
flowchart TD
    N["Pages du site<br/>src/presentation/frontend"] --> API["Adresses du serveur<br/>src/presentation/api"]
    API --> APP["Actions<br/>src/application"]
    APP --> DOM["Règles de l'entrepôt<br/>src/domain"]
    APP --> INF["Outils techniques<br/>src/infrastructure"]
    INF --> DB[("Base SQLite")]
    INF --> X["Fichiers Excel et QR codes"]
```

## 5. Qui peut faire quoi

```mermaid
flowchart LR
    PU["Achats"] --> R1["Commandes et livraisons"]
    WA["Entrepôt"] --> R2["Pesée, placement, surveillance, sortie, dommages"]
    AD["Administration"] --> R1
    AD --> R2
```