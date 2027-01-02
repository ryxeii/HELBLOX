<p align="center"><img src="docs/helblox/HELBLOX.png" width="88" alt="HELBLOX"></p>

# HELBLOX 2.6

**Moving from 2.5 to 2.6 requires a one-time manual download.** A limitation in the older updater prevents automatic migration. Exit HELBLOX from the system tray, download HELBLOX_Portable.zip, extract everything to a new folder and run HELBLOX.exe on the same PC and Windows account. Keep your profile and old folder until you verify your accounts and settings. From 2.6 onward, signed updates support optional automatic checks and installation after confirmation.

**[🌐 Official website](https://ryxeii.github.io/HELBLOX/)** · **[⬇ Download HELBLOX](https://github.com/ryxeii/HELBLOX/releases/latest/download/HELBLOX_Portable.zip)** · [Français](README_FR.md) · [Changelog](CHANGELOG.md) · [GPL-3.0](LICENSE)

Manage your Roblox accounts, games and windows in one Windows x64 interface.

![HELBLOX — Helyo Gold](5077193A-14ED-4A38-8A2F-3BBB4CF41147.jpg)


HELBLOX is a free Windows desktop app for organizing Roblox accounts, choosing experiences and arranging player windows. It uses the official Roblox client. No subscription or HELBLOX account is required.

- **Accounts:** select one account or a group, review destinations and queue launches with a configurable delay. A launch request is not proof of joining.
- **Games:** search by name, paste a Roblox link or Place ID, or browse 30 recommendations. Keep favorites and assign games to groups or individual accounts.
- **MultiView:** arrange windows across displays. External players participate in layout by default. Exclude a window from **Included windows**. **Stop All** applies only to sessions managed by HELBLOX.
- **Human verification:** a red dot identifies accounts needing attention. Complete the check in Roblox, then select **Accounts → ••• → Resume after verification**. Other accounts need not stop.
- **Appearance:** eight themes, optional animation and a performance mode.

### Install and update

1. Download **HELBLOX_Portable.zip**, not GitHub’s automatically generated source archive. Install the official Roblox client separately.
2. Extract the entire archive to a writable folder. Exit an earlier HELBLOX from its tray menu before switching versions. Run **HELBLOX.exe**. Closing the window normally minimizes it to the tray.
3. In **Settings → Updates**, check manually or enable automatic checks (at most once every 12 hours). Review signed release notes, update now or choose Later. Finish playing before installation. The app verifies the Ed25519 signature and SHA-256 digest, keeps the previous executable and restores it if the startup test fails.

The app can start offline. Search, sign-in, joining and release checks need network access. The updater does not use a GitHub access token; a private release is not available anonymously. Never share your local profile or private server links. Do not display private links in screenshots.

### First session

Use Windows x64, the official Roblox client, a browser and a writable folder. Python is not required. Add an account in **Accounts**, then type a name into **Games**. Use **+** to save a game or **☆** to favorite it. Choose a destination, select accounts and click **Launch Selected** once. Check each status before retrying. In MultiView, green means active, orange means pending or needs attention, and red means inactive.

### FAQ

**Where is my data?** Your local profile lives in `%LOCALAPPDATA%\HELBLOX\live275`, outside the installation. Keep it private. Do not copy it into bug reports. Back it up privately while the app is closed before changing PCs. Encrypted data may depend on the original Windows environment.

**No update found?** Check connectivity and the [stable release](https://github.com/ryxeii/HELBLOX/releases/latest). Never install a rejected update. If needed, close HELBLOX and restore the previous executable from the adjacent rollback folder.

**How do I reduce animation?** Settings → Performance Mode. Cursor effect is a separate preference. [More help](Engine/PORTABLE.md) · [Report a bug](https://github.com/ryxeii/HELBLOX/issues/new/choose)

## Eight themes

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
