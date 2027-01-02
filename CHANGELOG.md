## HELBLOX 2.6

### Français
- Groupes de comptes : création, modification, sélection multiple et filtrage.
- MultiView : association des fenêtres, exclusion et réintégration, indicateurs synchronisés.
- Auto Rejoin : meilleure reconnaissance des clients déjà lancés et annulation des relances en cours avec Tout arrêter.
- Connexion isolée dans les navigateurs compatibles, traductions et menus de langue améliorés.
- Mises à jour signées : contrôle Ed25519 et SHA-256, sauvegarde locale et redémarrage après installation.

**Depuis 2.5** : installez manuellement l’archive portable (voir PORTABLE.md). Si Roblox reste ouvert, les relances peuvent être suspendues après le redémarrage. Consultez Comptes. Les vérifications Roblox restent obligatoires.

### English
- Account groups: create, edit, select multiple members and filter.
- MultiView: window matching, exclusion and reintegration, synchronized status indicators.
- Auto Rejoin: improved recognition of running clients and cancellation of pending launches with Stop All.
- Isolated sign-in in compatible browsers, language menu and translation improvements.
- Signed updates: Ed25519 and SHA-256 verification, local backup and automatic restart after installation.

**From 2.5**: install the portable archive manually (see PORTABLE.md). If Roblox stays open, automatic reconnects may pause after restart. Check Accounts. Roblox verification requirements still apply.

## 2.5
MultiView exclusions and status, inline game search, shared language picker, independent cursor effect, animation resume and logo mask corrections.

## 2.4

**EN** — Cached tab content and artwork, native Windows taskbar identity, dedicated drag handle with drop feedback, continuous selection and deselection, discreet access to full legal credits.

**FR** — Pages et décors mis en cache, icône Windows native, poignée de déplacement avec aperçu, sélection et désélection continues, accès discret aux mentions détaillées.

## 2.3

**EN** — Drag a maximized title bar to restore the previous window size. MultiView includes external windows by default with individual exclusions. Stop All remains restricted to managed sessions. Human verification pauses only the affected account. 30 recommended games, discreet legal notices and signed GitHub updates.

**FR** — La barre de titre restaure la taille normale au glisser. MultiView inclut par défaut les fenêtres externes avec exclusions individuelles, sans élargir Tout arrêter. Pause ciblée pour vérification humaine. 30 jeux recommandés, mentions légales discrètes et mises à jour GitHub signées.

## 2.2

- Recherche par nom, créateurs et miniatures, cache local ; liens privés visibles dans les champs, stockage protégé inchangé.
- Menus à chevron, thèmes en plein cadre, signature Discord et carte 02 vers Ajouter un jeu.
- Animations à cadence fixe indépendantes de la souris. Géométrie normale distincte de l’état maximisé.
- Déplacement par la poignée uniquement, délai initial de 1 s, masquage de session distinct des réglages explicites.
- Vérification des mises à jour signées préparée, inactive sans dépôt ni clé de confiance.

## 2.0.1 — 31/12/2026

- Restauration de la fenêtre au second lancement, diagnostic local sans identifiants, soleil doré Windows.
- Sélection globale, compteur, lancement individuel, file annulable avec délai, détection des refus et arrêt des clients gérés, même masqués.
- MultiView : prise en charge du démarrage maximisé, ordre synchronisé, exclusions ; Auto Rejoin distinct de la présence.
- Quatre originaux intégrés, huit thèmes, animations adaptatives, galerie, éditeurs, recommandations locales et réglages Gaming.

## 2.0.0 — 30/12/2026

- Sept pages Qt, accueil illustré, galerie de huit thèmes, zone de notification et géométrie mémorisée.
- Sélection, ordre, groupes, jeux par compte ou par groupe, serveurs privés locaux protégés par DPAPI et Auto Rejoin intégré.
- Arbitrage par identifiant avant attente du moteur, vérification après attente et filtre d’appartenance par tracker. Les fermetures Roblox volontaires ne sont pas distinguées de façon certaine.
- Aperçu MultiView interactif, échange de positions, annulation, exclusions et visibilité. Placement externe optionnel. Profils graphiques sans redimensionnement.
- Migration versionnée des préférences, copie de secours et conservation du profil chiffré existant. Aucun test destructif sur les sessions actives. Les mesures 1.0.8 ne sont pas des résultats V2.

## 1.0.8 — Finalisation Windows
- Navigation simplifiée : retrait de la catégorie de macros et de ses commandes.
- Réduction des réveils graphiques en arrière-plan. Conservation des quatre thèmes, du moteur Evanovar, de la grille MultiView et du profil permanent.
- Mesures réelles et limites : voir AUDIT.md.

## 1.0.7
- MultiView seul gère la grille. Douze fenêtres réelles, 0 chevauchement, 97,10 % de la surface (hors interstices). Les cinq profils n’ont déplacé aucune fenêtre. 12→11→12, retour aux emplacements. Deux écrans à 96/120 DPI : 8+4 sans recouvrement, retour à ±1 px. Grille et verrou du profil permanent restaurés. Une reconnexion réelle avec changement de PID n’est pas certifiée.
- Optimisation Qt et affichage RSS/privé ; détails et limites dans [AUDIT.md](./AUDIT.md) et [Mesures-12-joueurs.csv](./Mesures-12-joueurs.csv). Comparaisons à froid 5/15/30 min effectuées sur 1.0.6, pas répétées sur 1.0.7. 15 présentations/s, 1216,97 Mio RSS et 887,10 privés à 30 min. La qualité manuelle et la résolution de rendu interne n’ont pas pu être confirmées. Les objectifs mémoire restent non atteints avec 12 comptes.
- Sources touchées : Engine/layout.py, smart.py, shell.py, desktop.py, prepare.py, solar.py, working_set.py, contrôles Qt et tests. Moteur 90591aa inchangé. Pas de modification des exécutables précédents.

## 1.0.6
MultiView peut centrer et plafonner les zones clientes dans ses propres cellules, sans second moteur. Le réglage « remplir les cellules » annule ce plafond. Correction du libellé Appliquer après changement de mode. Images décodées sans rétention du JPEG complet dans le cache Qt ; composition statique en Performance. Voir les mesures dans Engine/OPTIMIZER.md.

## 1.0.5 — caches graphiques réduits, mesures Windows dans PROJECT_STATE.md

# HELBLOX 1.0.4 — 27 décembre 2026

- Retour des quatre images HELBLOX d’origine : soleil, relief, symbole et lettrage. Cadrage indépendant des animations. À propos : coucher de soleil, quatre plans de montagnes, parallaxe, étoiles, météorites, reflets et particules réactives.
- Optimisation : Automatique et Manuel, cinq préréglages et Personnalisé, bouton Appliquer, lecture des préférences et état différé. Dimension de zone cliente distinguée du rendu 3D.
- Moteur, MultiView, migration et Stop All validés en 1.0.3 conservés. Ne pas confondre ces validations avec une recette complète de 1.0.4.

EN: Original artwork, layered animated About screen, redesigned optimization with explicit status. See PORTABLE.md.

# HELBLOX 1.0.3 — 27 décembre 2026

- MultiView : port de la source originale MultiView R0blox 1.2. Cibles DWM dès le premier placement, espacement 6 px, contrôle à ±2 px, suivi de taille indépendant du déplacement, reconnexions et écrans multiples. Ancien raccourci de placement Evanovar désactivé.
- Logo vectoriel complet, reflet, halo, étoiles et traînées animés, sans météorites imprimées. Arrêt des animations en Performance.
- Comptes : Tout arrêter / Stop All Roblox, confirmation, suspension et contrôle de sortie. Aucun arrêt forcé des processus sans fenêtre.
- Profil Windows commun et migration locale unique. Voir PORTABLE.md avant la première ouverture.
- Tableau : instances, fenêtres masquées, agents tray et rôles inconnus, ressources séparées et nom si association disponible.
- Validation en jeu à compléter. Aucun résultat de performance garanti.

English: Restored original MultiView placement, scalable layered logo, confirmed Player shutdown, stable encrypted local profile and separate window/helper metrics. Live gameplay validation pending.

# HELBLOX 1.0.2 — 27 décembre 2026

Version de préparation bêta Windows x64, issue de 1.0.1 (3745a6e). Moteur Evanovar 2.7.5 inchangé.

- MultiView 2.0 : calcul adaptatif par surface, grille manuelle ou automatique, verrou de taille indépendant, aperçu cible/réel. Détection des changements de fenêtres et d’écrans. Relecture Win32, seconde tentative bornée sur cadre visible DWM et retour demandé en cas d'échec. Pas de correction continue des déplacements.
- Priorité de la grille automatique ou du verrou sur les tailles Optimizer. Une application manuelle seule ne réserve pas les dimensions.
- Smart Optimizer facultatif : trois objectifs, réserve RAM, estimation sur la charge observée, temporisation et préférences différées. Les réglages 15 FPS / 1 utilisent le même mécanisme XML que la 1.0.1.
- Dashboard : fenêtres distinctes des processus, RAM moyenne par fenêtre principale, charge HELBLOX séparée, GPU global et capacité VRAM si disponibles.
- Headless : compteurs, coordination du masquage et des retours identifiés avec le gestionnaire actif. Aucun arrêt du rendu garanti.
- Voir [guide](PORTABLE.md) dans la distribution portable, ou [guide source](Engine/PORTABLE.md) dans le dépôt. Admin privé.

English — Adaptive MultiView, verified placement, optional resource-based recommendations and deferred preferences, separate process metrics, coordinated visibility and scoped local sequences. Field testing is still required; no performance gain guaranteed.
