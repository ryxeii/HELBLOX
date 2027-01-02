<p align="center"><img src="docs/helblox/HELBLOX.png" width="88" alt="HELBLOX"></p>

# HELBLOX 2.6

**Migration 2.5 → 2.6 : téléchargement manuel exceptionnel.** Une limitation de l’ancien système empêche la mise à jour automatique. Quittez HELBLOX depuis la zone de notification, téléchargez HELBLOX_Portable.zip, extrayez tout dans un nouveau dossier et lancez HELBLOX.exe sur le même PC avec le même compte Windows. Conservez votre profil et l’ancien dossier jusqu’à vérification. Dès la 2.6, les mises à jour signées fonctionnent avec recherche automatique facultative et installation après confirmation.

**[🌐 Site officiel](https://ryxeii.github.io/HELBLOX/fr/)** · **[⬇ Télécharger HELBLOX](https://github.com/ryxeii/HELBLOX/releases/latest/download/HELBLOX_Portable.zip)** · [English](README.md) · [Changelog](CHANGELOG.md) · [GPL-3.0](LICENSE)

Organisez vos comptes Roblox, vos jeux et vos fenêtres dans une seule interface Windows x64.

![HELBLOX — Helyo Gold](5077193A-14ED-4A38-8A2F-3BBB4CF41147.jpg)


HELBLOX est une application Windows gratuite pour organiser ses comptes Roblox, choisir un jeu et répartir les fenêtres sur plusieurs écrans. Elle utilise le client officiel Roblox, sans abonnement ni compte HELBLOX.

- **Comptes :** sélection individuelle ou groupée, destinations par compte et file de lancement avec délai réglable. Une demande envoyée ne garantit pas une connexion.
- **Jeux :** recherchez un nom, collez un lien ou un Place ID, ou parcourez 30 recommandations. Enregistrez vos favoris et attribuez-les aux comptes ou groupes.
- **MultiView :** les fenêtres externes participent au placement par défaut. Décochez-les dans **Fenêtres incluses** pour les exclure. **Tout arrêter** reste limité aux sessions gérées par HELBLOX.
- **Vérification humaine :** un point rouge indique les comptes en pause. Validez dans Roblox, puis choisissez **Comptes → ••• → Reprendre après vérification**. Les autres comptes restent indépendants.
- **Apparence :** huit thèmes, animations facultatives et mode Performance.

### Installer et mettre à jour

1. Téléchargez **HELBLOX_Portable.zip**, et non les sources générées par GitHub. Installez séparément le client officiel Roblox.
2. Extrayez tout le ZIP dans un dossier accessible en écriture. Quittez la version précédente depuis la zone de notification, puis ouvrez **HELBLOX.exe**. Par défaut, la croix réduit la fenêtre dans cette zone.
3. Dans **Paramètres → Mises à jour**, lancez une vérification ou activez la recherche automatique (une fois toutes les 12 heures au maximum). Consultez les nouveautés et acceptez ou reportez l’installation. Terminez vos sessions au préalable. HELBLOX vérifie la signature Ed25519 et le SHA-256, sauvegarde le binaire précédent et le restaure si le test de démarrage échoue.

Le démarrage reste possible hors ligne. La recherche, la connexion, les jeux et les mises à jour nécessitent Internet. Aucun jeton GitHub n’est demandé : une Release privée n’est pas accessible anonymement. Ne partagez jamais votre profil ni vos liens privés, notamment dans les captures.

### Première utilisation

Prévoyez Windows x64, le client officiel Roblox, un navigateur et un dossier accessible en écriture. Python n’est pas nécessaire. Ajoutez un compte dans **Comptes**, puis recherchez un nom dans **Jeux**. Cliquez sur **+** pour ajouter le jeu ou **☆** pour le mettre en favori. Choisissez une destination, sélectionnez les comptes et lancez la sélection une seule fois. Vérifiez les états avant de réessayer. Dans MultiView, vert signifie actif, orange en cours ou à vérifier, rouge inactif.

### Questions fréquentes

**Où sont mes données ?** Le profil local se trouve dans `%LOCALAPPDATA%\HELBLOX\live275`, hors de l’installation. Ne le joignez jamais à un rapport de bug. Avant de changer de PC, sauvegardez-le en privé après fermeture. Les données chiffrées peuvent dépendre de l’environnement Windows d’origine.

**Mise à jour indisponible ?** Vérifiez Internet et la [version stable](https://github.com/ryxeii/HELBLOX/releases/latest). N’installez jamais une mise à jour rejetée. Si nécessaire, quittez HELBLOX et restaurez l’ancien exécutable depuis le dossier rollback voisin.

**Comment réduire les animations ?** Paramètres → Mode Performance. L’effet du curseur est réglable séparément. [Aide](Engine/PORTABLE.md) · [Signaler un bug](https://github.com/ryxeii/HELBLOX/issues/new/choose)

## Huit thèmes

Helyo Gold · Obsidian Ruby · Midnight Blue · Solar Light · Astral Eclipse · Emerald Aurora · Sakura Dawn · Sunset Mirage

![Sunset Mirage](docs/helblox/Theme-8.png)

## Screenshots / Captures

Demo data only · Données de démonstration uniquement.

| Accounts / Comptes | Games / Jeux |
|---|---|
| ![Accounts](docs/helblox/Accounts.png) | ![Games](docs/helblox/Games.png) |
| **MultiView** | **Settings / Paramètres** |
| ![MultiView](docs/helblox/MultiView.png) | ![Settings](docs/helblox/Settings.png) |

## Source and credits / Sources et crédits

HELBLOX by rÿxeï · Independent project, not affiliated with Roblox. / Projet indépendant, non affilié à Roblox.

<details>
<summary>Engine attribution / Attribution du moteur · GPL-3.0</summary>

Based on / basé sur [Roblox Account Manager](https://github.com/evanovar/RobloxAccountManager) by Evanovar and contributors, revision `90591aa643b1415ff5ffeff4df2f7b9e2a0f2715`. Changes / modifications : Qt interface, local privacy controls, launcher coordination, window management and signed updates.

[HELBLOX-Engine-source.zip](https://github.com/ryxeii/HELBLOX/releases/download/v2.6/HELBLOX-Engine-source.zip)

</details>

[GNU GPL v3](Engine/LICENSE) · [Oxanium – SIL OFL](OFL.txt). The portable archive includes corresponding source code and build scripts in **Sources/** and third-party notices in **notices/**. / Les sources correspondantes et scripts de compilation sont dans **Sources/**, les mentions tierces dans **notices/**. [Build / Compilation](BUILD.md).

[Third-party notices / Notices tierces](notices/) · [Release guide / Publication](RELEASING.md)

**Developed by rÿxeï** · [Discord](https://discord.com/users/1466889406773461177)
