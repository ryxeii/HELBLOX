# HELBLOX 2.5 — moteur Python/Qt

Voir [TRANSFERT](../TRANSFERT.md) pour la compilation, les tests et la restauration. Le code actif est desktop.py → studio.py → shell.py, les illustrations et la grille sont dans scenes.py, about.py et layout.py. prepare.py vérifie le commit amont avant de générer .cache/hb-source-25. Les correctifs d’arbitrage, de confidentialité et de sauvegarde sont appliqués à cette copie, pas au checkout. Les indications antérieures ci-dessous sont historiques.

# Moteur Python — audit du 27/12/2026

## Ancienne distribution Windows (1.0.8)

La livraison 1.0.8 sur le poste de développement est isolée dans out/1.0.8/Final (Engine/build.ps1 -Versioned, puis python Engine/transfer.py --versioned). Dans une extraction neuve, le lanceur donne priorité à out/Final. Utiliser un clone distinct de toute installation active. Engine/transfer.py exige deux dépôts propres, les sauvegardes d’origine dans out et les notices du build.

Voir [utilisation FR/EN](PORTABLE.md). Exécutables autonomes dans out/Final. La commande PowerShell suivante publie les deux programmes après la restauration du tag et des dépendances verrouillées. La préparation produit une copie de travail locale ; aucun fichier du tag n'est réécrit. Le lanceur du projet utilise le binaire avec --workspace-profile si disponible.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File Engine/build.ps1
```

## Application Qt HELBLOX — développement

Depuis la racine HELBLOX, après installation du tag comme indiqué ci-dessous :

```powershell
RobloxAccountManager\.venv\Scripts\pythonw.exe Engine\desktop.py
```

Le raccourci de développement [HELBLOX.cmd](../HELBLOX.cmd) appelle la même entrée. Fermer Evanovar avant utilisation ; ne pas relancer Evanovar pendant que HELBLOX utilise le profil. Ne jamais distribuer le cache ou les données. Profil Windows stable partagé entre builds normaux ; --smoke ne le charge pas. Les sauvegardes chiffrées liées au matériel ne sont pas un moyen de migration. Le tag original peut conserver le mot de passe ; la préparation HELBLOX désactive cette capture dans la connexion normale sans effacer les anciens profils. Privilégier la connexion officielle sans mot de passe. Arrêter la surveillance Auto-Rejoin avant une fermeture volontaire. Le profil ne doit pas activer les personnalisations de fichiers, les optimisations de mémoire forcées ou le serveur WebSocket.

Test sans accès au profil : `RobloxAccountManager\.venv\Scripts\python.exe Engine\desktop.py --smoke`. Utilise un dossier temporaire système et n'active pas Multi Roblox. Pour les tests unitaires ci-dessous, utiliser aussi test_rejoin.py (boucle originale, présence et relance simulées) et test_windows.py (fenêtre Windows de test, hors du jeu).

Origine : [Evanovar et contributeurs](https://github.com/evanovar/RobloxAccountManager/tree/v2.7.5), [GPL v3](LICENSE), [Oxanium OFL](../OFL.txt). Couche Qt HELBLOX distincte du tag. L'ancien binaire WPF n'est pas cette application. La version autonome utilise le même point d’entrée.

**A, fork local Python** sur la branche helblox/engine-275 du [tag Evanovar 2.7.5](https://github.com/evanovar/RobloxAccountManager/releases/tag/v2.7.5), 90591aa643b1415ff5ffeff4df2f7b9e2a0f2715. Garder modules et tests ensemble sans lancer Qt, serveur WebSocket, mise à jour ou moteur de reconnexion. B ajouterait IPC et deux runtimes ; C impliquerait de porter les composants. Avantage de simplicité, pas de gain mémoire mesuré. Aucun changement C# ou graphique. Le clone indépendant est ignoré du dépôt parent. Crédit Evanovar et contributeurs, [GPL v3](https://github.com/evanovar/RobloxAccountManager/blob/v2.7.5/LICENSE) ; conserver licence, sources correspondantes et mentions des modifications lors de toute redistribution.

## Carte du tag (chemins sous src)

| Fonction | Point d'entrée et relais | Écart HELBLOX 0.1/0.2 |
|---|---|---|
| Ajout, connexion | features/account_actions.py:add_account → classes/account_manager.py:RobloxAccountManager.add_account, setup_browser_driver, wait_for_login | WebView2 temporaire, pas Selenium |
| Identité | extract_user_info : /my/account/json (Name, UserId), puis classes/roblox_api.py:RobloxAPI.get_user_info_from_api (name, id) | 0.1 déclaratif ; 0.2 second schéma uniquement |
| Sessions | RobloxAccountManager.load_accounts, save_accounts, _write_accounts_file ; classes/encryption.py:HardwareEncryption, PasswordEncryption | Pas de persistance HELBLOX. Ne pas reprendre capture de mots de passe, extraction de sessions ou export de secrets. |
| Place et Player | account_actions.join_place / join_place_all → RobloxAccountManager.launch_roblox → features/launch_monitor.py:wait_for_launch_slot → RobloxAPI.launch_roblox / _execute_launch | Ticket par compte et marqueur de lancement côté référence ; HELBLOX ne transmet qu'une destination au navigateur, sans garantie de transfert au Player |
| Privé | join_vip_server, RobloxAPI.resolve_share_url, features/private_servers.py:server_link | 0.2 ouvre le lien sans résoudre la session |
| Multi | account_actions._enable_multi_roblox, _try_storage_locks, _release_multi_roblox_resources | Modes externes au client, mais interventions sur unicité et stockage partagé ; non activés. Aucun succès de commande ne certifie deux sessions. |
| Processus | features/presence.py:PresenceScanner._do_scan, _resolve_pid_user_id, get_roblox_processes ; features/window_log_probe.py:probe_open_log_paths | Corrélation par indices des journaux, PID + création ; 0.2 association manuelle. Snapshot de processus ≠ compte en jeu. |
| Rejoin | features/auto_rejoin.py:AutoRejoinWorker._run, _launch_and_track, _is_in_game ; RobloxAPI.get_player_presence | Absence de job non éliminatoire dans _is_in_game si job attendu ; notre contrôle exige cette preuve. Relance suspendue. |
| Headless | features/headless_manager.py:HeadlessManager._scan_loop, hide_roblox_window, show_roblox_window → window_operations.show_window_async | Hors priorité |

## Diagnostic

0.1 : un Player à la connexion, aucun compte en jeu. Navigation games/start sans liaison d'identité ; pas de trace permettant de trancher entre réutilisation, échec du second lancement ou verrou. 0.2 : 13 AUTH_NO_ID sur profil 1, aucun lot. La branche indique HTTP 200 mais id absent/non entier positif ou name absent/vide. Pas de corps conservé : impossible d'attribuer le défaut à un champ précis. Ne pas confondre ce problème avec le verrou.

[Guide](https://www.evanovarram.com/documentation/multi-roblox) et tag divergent : commit 15466ce accepte une commande envoyée ; c2b4a3a permet un démarrage Handle64 avec client ouvert. Voir [#73](https://github.com/evanovar/RobloxAccountManager/issues/73) (9/12), [#83](https://github.com/evanovar/RobloxAccountManager/issues/83) (mauvais compte au défi), [#85](https://github.com/evanovar/RobloxAccountManager/issues/85) (isolation native non planifiée), [#91](https://github.com/evanovar/RobloxAccountManager/issues/91) (détection prématurée). Signalements historiques, pas des preuves sur le Player 0.751.0.7511605. Depuis le tag jusqu'à b353136 : README, CI et uv.lock seulement, aucun correctif src.

## Reproduction

Cloner le dépôt dans RobloxAccountManager, checkout du tag et contrôler le SHA complet. Depuis le clone : uv sync --frozen --group build, puis .venv/Scripts/python.exe scripts/run_tests.py --all (unittest, Qt offscreen, données temporaires). Python 3.15.3, Selenium 4.54.0, PySide6 6.12.1, psutil 7.2.5, requests 2.54.2, PyCryptodome 4.7.0. scripts/build.cmd et build.py orchestrent validation, paquet et démarrage ; packaging/EvanovarRAM.spec inclut Selenium et ressources sans console. Aucun build demandé ici.

Pour le test HELBLOX, définir PYTHONPATH sur le src du clone et RAM_DATA_DIR sur un dossier de test local puis exécuter .venv/Scripts/python.exe ../Engine/test_evidence.py. Réutilise _identity_matches du tag. Ne reçoit aucun secret. Les entrées doivent représenter le même instant et des identités vérifiées indépendamment : ce contrôle ne collecte pas les données, ne lance pas Roblox et ne valide pas à lui seul la coexistence.
