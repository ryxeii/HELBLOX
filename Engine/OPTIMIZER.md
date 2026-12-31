## 2.5 — cibles et limites

Automatic propose Extreme, Farm ou Eco selon CPU logique, RAM et sélection. Manual permet aussi Gaming. Cibles : 15/1, 30/1, 60/5 ou Gaming 120/10 personnalisable. Sans limite supplémentaire réutilise la valeur d’origine, sans promettre des FPS illimités. Disabled + Appliquer restaure la sauvegarde. Fermer Roblox avant application ; en cas de conflit, aucune restauration forcée. Le profil choisi est sauvegardé automatiquement, l’application des préférences Roblox est explicite. Aucun déplacement de fenêtre. La lecture XML ne mesure ni les FPS, ni la qualité effective, ni la résolution. Les résultats ci-dessous sont historiques.

## 1.0.8 — comportement actuel

Les mesures historiques ci-dessous concernent des versions précédentes. Le plafond de grille 1.0.6 a été supprimé. Lorsque MultiView gère la grille ou la taille, les profils ne modifient plus les fenêtres, même si une ancienne préférence a été conservée. Hors MultiView, seuls les redimensionnements explicitement demandés s'appliquent. Les valeurs 15/1 ne constituent pas une mesure en jeu. Ni réglage AMD global, ni purge, ni injection. Voir AUDIT.md pour les comparaisons 1.0.1/1.0.6, les paliers à froid et les limites.

## 1.0.6 — Mesures Windows du 27/12/2026

Deux séries successives de 15 s, mêmes quatre joueurs, HELBLOX réduit. Présentations DXGI par PresentMon 2.6.1 (binaire signé, non distribué), compteurs GPU Engine 3D filtrés par PID, CPU normalisé et RSS sur 14 relevés par phase. Les quatre CrashHandler sont exclus. Les comparaisons portent sur la taille cliente appliquée avec la grille, pas sur un changement de qualité. Les deux séries utilisent la même préférence 15/1.

| PID | RSS 1269×672 → 854×480 (Mio) | Présentations/s avant → après | p95 intervalle (ms) avant → après |
|---|---:|---:|---:|
|12804|1255,92 → 1246,81|15,000 → 15,003|69,79 → 70,28|
|32400|1247,67 → 1242,10|15,002 → 15,000|69,54 → 69,33|
|37048|1249,75 → 1250,12|15,001 → 14,999|69,60 → 69,25|
|49916|1232,86 → 1221,04|15,000 → 15,002|69,61 → 69,84|

CPU 4,69 → 4,65 %, somme GPU 3D 3,63 → 2,98 %, RSS moyen 1246,55 → 1240,02 Mio. Faible différence RAM, pas de garantie de gain. Des essais précédents non isolés pendant le développement ont aussi montré 8 à 15 présentations/s : la limite ne garantit pas la fluidité. Pas de preuve de qualité interne 1/10 ni de rendu interne 480p. Aucun redémarrage des joueurs ni changement des préférences XML pour ce comparatif.

Interface Qt source sur profil temporaire : démarrage 146,7 ; pic À propos 170,2 ; retour 149,6 ; Performance 149,6 Mio. 330 widgets et 16 threads stables après chargement sur quatre cycles. Comparatif 1.0.5 : respectivement 150,5 / 178,7 / 158,0 / 158,1. Ces mesures n'incluent pas le lanceur PyInstaller ni les données réelles.

# Optimisation 1.0.4 — limites et diagnostic

Le code de gestion XML est identique à 1.0.1. En 1.0.3, sans la case « FPS + qualité globaux », un profil manuel ne demandait que des dimensions extérieures. En 1.0.4, Appliquer demande systématiquement le couple FPS/qualité partagé ; le choix de fenêtres ne concerne que la taille. La cible de zone cliente est convertie avec les écarts mesurés entre GetClientRect et GetWindowRect puis relue. Cette opération est bloquée si la grille automatique ou le verrou MultiView est actif.

La demande et son état en attente persistent dans le profil utilisateur. Relecture de FramerateCap et SavedQualityLevel, sauvegarde locale des valeurs précédentes, vérification des conflits et écriture atomique uniquement lorsque les clients sont arrêtés. Aucun changement de pilote, de binaire ou de fichier pendant une partie. La préférence XML n’est pas une API contractuelle. Une valeur relue ne valide ni le mode Manuel ni les performances du jeu.

Références : [qualité graphique manuelle](https://en.help.roblox.com/hc/en-us/articles/203314310-Graphics-Quality), [limites FPS publiées](https://devforum.roblox.com/t/introducing-the-maximum-framerate-setting/2995965), [unités du viewport](https://create.roblox.com/docs/reference/engine/classes/Camera). Aucun contrôle indépendant de rendu 480p trouvé dans les interfaces publiques consultées. La cible 854 × 480 concerne donc la zone cliente. Le minimum 15 FPS est expérimental. Voir PORTABLE.md pour les profils.

## Estimation de capacité

La demande utilise le maximum du nombre de fenêtres, de la sélection Dashboard, de la sélection Comptes et de 1. Le coût mémoire observé est borné en dessous à 0,65 Gio (1,05 sans observation). Capacité indicative = nombre actuel + partie entière de (disponible − réserve) / coût. Le score tient compte des processeurs logiques, de la capacité VRAM déclarée, de la charge CPU/GPU globale et de l’objectif. Le GPU global n’est pas attribué aux comptes.
