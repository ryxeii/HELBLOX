# Windows x64 build / Compilation Windows x64

Extract HELBLOX-source.zip into a clean folder and run the commands below from there. Use the exact upstream Git revision. The matching upstream source snapshot is also provided as HELBLOX-Engine-source.zip. The preparation step checks the revision and writes its changes only into a generated directory.

Extraire HELBLOX-source.zip dans un dossier vide et exécuter les commandes ci-dessous depuis ce dossier. Le moteur correspondant est également fourni dans HELBLOX-Engine-source.zip. La préparation contrôle le commit amont avant d’appliquer ses changements dans un dossier généré, sans modifier le dépôt moteur.

Prerequisites / Prérequis : Windows x64, Git, uv, PowerShell, Python 3.15.3.

~~~powershell
git clone https://github.com/evanovar/RobloxAccountManager.git RobloxAccountManager
git -C RobloxAccountManager checkout --detach 90591aa643b1415ff5ffeff4df2f7b9e2a0f2715
uv sync --project RobloxAccountManager --frozen --group build
./Engine/build.ps1 -Versioned
./out/2.6-rc/Final/HELBLOX.exe --smoke
~~~

[License / Licence](Engine/LICENSE) · [Changelog](CHANGELOG.md). The smoke test uses a separate temporary profile. / Le contrôle utilise un profil temporaire distinct.
