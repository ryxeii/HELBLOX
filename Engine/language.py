# SPDX-License-Identifier: GPL-3.0-only
"""Translate presentation strings, without translating user data or engine identifiers."""
import re
from PySide6.QtCore import QEvent, QObject, QSignalBlocker
from PySide6.QtWidgets import (QApplication,QAbstractButton,QLabel,QLineEdit,QComboBox,
                                QMessageBox,QMenu,QDialog,QListWidget)

PAIRS = [
("F8  ·  Stop     /     F9  ·  Pause     /     F10  ·  Finish","F8  ·  Arrêt     /     F9  ·  Pause     /     F10  ·  Terminer"),
("Stop All Roblox","Tout arrêter"),("Resume","Reprendre"),("Add","Ajouter"),
("Play","Lire"),("Countdown","Décompte"),("Record","Enregistrer"),("Finish","Terminer"),("Start","Démarrer"),
("Pause / Resume","Pause / Reprendre"),("Stop","Arrêter"),("Delete","Supprimer"),("Save","Sauvegarder"),
("Load","Charger"),("Ready","Prêt"),("Playing","Lecture"),("Recording","Enregistrement"),
("Waiting","Attente"),("Paused","En pause"),("Repetitions","Répétitions"),("Interval","Intervalle"),
("Emergency stop","Arrêt d’urgence"),("Local canvas only · clicks, movement and arrows · no external input",
"Zone locale uniquement · clics, mouvements et flèches · aucune saisie externe"),
("RAM · Reserve","RAM · Réserve"),
("Automatic grid","Grille auto"),("Lock size","Verrouiller la taille"),
("Close selection","Fermer la sélection"),("Custom","Personnalisé"),("Only dashboard selection","Sélection du tableau de bord uniquement"),
("Manual targets: Esc → Settings → Manual graphics and maximum frame rate. If 15/30 FPS are missing, use the lowest available. Window size ≠ render resolution.","Objectifs manuels : Échap → Paramètres → Mode graphique manuel et fréquence maximale proposée. Si 15/30 FPS sont absents, choisir le minimum disponible. Taille extérieure ≠ résolution de rendu."),
("Export","Exporter"),("Import","Importer"),("Warning","Attention"),("Information","Information"),
("Enter password","Saisir le mot de passe"),("Unlock","Déverrouiller"),
("Open Games Selector","Ouvrir les jeux"),("Show UI","Afficher HELBLOX"),
("Add Auto Hide","Masquage automatique"),("Remove Auto Hide","Désactiver le masquage"),
("Refresh","Actualiser"),("Check Cookie","Vérifier la session"),("Check Cookies","Vérifier les sessions"),
("Remove from Group","Retirer du groupe"),("Rename Group","Renommer le groupe"),
("Custom","Personnalisé"),("Copy Username","Copier le pseudo"),
("Enable EcoQoS","Activer EcoQoS"),("Restore EcoQoS","Restaurer EcoQoS"),
("EcoQoS: visible windows only. May reduce smoothness.","EcoQoS : fenêtres visibles uniquement. Peut réduire la fluidité."),
("Search accounts (Ctrl+F)","Rechercher un compte (Ctrl+F)"),("VIP Link or Link Code","Lien VIP ou code"),
("[HARDWARE ENCRYPTED]","[CHIFFRÉ SUR CE PC]"),("[PASSWORD ENCRYPTED]","[CHIFFRÉ PAR MOT DE PASSE]"),
("No Auto Hide accounts, press Add Auto Hide Account.","Aucun compte configuré. Cliquez sur « Masquage auto par compte »."),
("No Auto Hide accounts or running clients, press Add Auto Hide Account.","Aucun compte configuré ou actif. Cliquez sur « Masquage auto par compte »."),
("Confirm Removal","Confirmer la suppression"),("Remove Account","Supprimer le compte"),
("Remove Auto-Rejoin","Retirer la reconnexion"),("Delete Group","Supprimer le groupe"),
("Kill Roblox Processes","Fermer Roblox"),("Close every running Roblox process?","Fermer tous les processus Roblox ?"),
("Error","Erreur"),("Delete","Supprimer"),("No Selection","Aucune sélection"),
("Dashboard","Tableau de bord"),("Accounts","Comptes"),("Settings","Paramètres"),
("About","À propos"),("Performance Optimizer","Optimisation"),("Account List","Liste des comptes"),
("Add Account","Ajouter un compte"),("Remove","Supprimer"),("Search accounts","Rechercher un compte"),
("All","Tous"),("Edit Note","Modifier la note"),("Refresh List","Actualiser"),
("Launch Roblox Home","Accueil Roblox"),("Recent games","Jeux récents"),
("Join Place ID","Rejoindre"),("Place ID","ID du lieu"),("Private Server Link (Optional)","Serveur privé (facultatif)"),
("VIP Server Link or Code","Lien ou code du serveur"),("Right-click for actions","Clic droit pour les actions"),
("Enable Multi Roblox","Activer Multi Roblox"),("Default","Par défaut"),("Method:","Méthode :"),
("Status: Disabled","État : désactivé"),("Status: Running (Default)","État : actif (par défaut)"),
("Start All","Tout démarrer"),("Stop All","Tout arrêter"),("Start","Démarrer"),("Stop","Arrêter"),
("Start Monitoring","Démarrer le suivi"),("Stop Monitoring","Arrêter le suivi"),
("Enable Headless Manager","Activer le masquage"),("Add Auto Hide Account","Masquage auto par compte"),
("Scan Interval","Intervalle"),("Show All","Tout afficher"),("Hide All","Tout masquer"),
("Show","Afficher"),("Hide","Masquer"),("Edit","Modifier"),("Copy","Copier"),("Clear","Effacer"),
("Hide Roblox windows while the clients keep running. Auto Hide accounts are hidden every time they open, even after Auto-Rejoin.",
 "Masquer les fenêtres sans arrêter les clients. Le masquage automatique est réappliqué après reconnexion."),
("Hide Window","Masquer la fenêtre"),("Show Window","Afficher la fenêtre"),
("Edit Auto-Rejoin","Modifier Auto-Rejoin"),("Add Account to Auto-Rejoin","Ajouter un compte à Auto-Rejoin"),
("Ctrl / Shift to select multiple accounts","Ctrl / Maj pour sélectionner plusieurs comptes"),
("Join a place","Rejoindre un lieu"),("Join a user","Rejoindre un joueur"),
("Private server link or code (optional)","Lien ou code privé (facultatif)"),
("Job ID (optional)","ID du serveur (facultatif)"),("optional","facultatif"),
("Username or user ID","Pseudo ou ID"),("Roblox username or user ID","Pseudo Roblox ou ID"),
("Monitoring","Surveillance"),("Check every","Vérifier toutes les"),("Maximum retries","Nombre maximal d’essais"),
("Check account presence","Vérifier la présence du compte"),
("Also check the joined game","Vérifier également le jeu rejoint"),
("Check internet before launch","Vérifier Internet avant le lancement"),
("Temporary lock after repeated launches","Pause après des lancements répétés"),
("Save Changes","Enregistrer les modifications"),("Save","Sauvegarder"),("Close","Fermer"),
("Cancel","Annuler"),("Yes","Oui"),("No","Non"),("Confirm","Confirmer"),
("Exit","Quitter"),("Show UI","Afficher HELBLOX"),("Copy Username","Copier le pseudo"),
("Move to Group","Déplacer vers un groupe"),("New Group","Nouveau groupe"),
("No accounts, use 'Add Account' to add one.","Aucun compte. Cliquez sur « Ajouter un compte »."),
("No accounts monitored, Press Add Account.","Aucun compte surveillé. Cliquez sur « Ajouter un compte »."),
("Confirm Launch","Confirmer le lancement"),("No selection","Aucune sélection"),
("Please select at least one account first.","Sélectionnez au moins un compte."),
("Missing Place ID","ID du lieu manquant"),
("Enter a Place ID or a Private Server Link.","Saisissez un ID de lieu ou un lien de serveur privé."),
("Roblox is currently running.\nMulti Roblox (default) must be enabled before Roblox starts.\nDo you want to close all Roblox processes now?",
 "Roblox est en cours d’exécution.\nMulti Roblox doit être activé avant son démarrage.\nFermer tous les processus Roblox maintenant ?"),
("Application mode","Mode de l’application"),("Arrange","Organiser"),("Visible window","Fenêtre visible"),
("Working set","RAM résidente"),("Filter session events","Filtrer les événements de la session"),
("Auto-scroll","Défilement"),("Export TXT","Exporter TXT"),("Restore windows","Restaurer les fenêtres"),
("Apply","Appliquer"),("Restore","Restaurer"),("All displays","Tous les écrans"),
("Include taskbar area","Inclure la zone de la barre des tâches"),
("Smart Full Screen Grid    ·    Preview per display\nThe minimum client size can limit the layout.",
 "Smart Full Screen Grid    ·    Aperçu par écran\nLa taille minimale du client peut limiter la grille."),
("Full effects","Effets complets"),("Reduced effects","Effets réduits"),("Effects off","Sans effets"),
("Effects in Normal mode","Effets en mode Normal"),("Minimize to tray","Réduire dans la zone de notification"),
("Export appearance","Exporter l’apparence"),("Import appearance","Importer l’apparence"),
("Reset appearance","Réinitialiser l’apparence"),("Language","Langue"),
("Normal   ·   1 s\nConfigured effects","Normal   ·   1 s\nEffets selon préférences"),
("Performance   ·   10 s\nAnimations off","Performance   ·   10 s\nAnimations désactivées"),
("Encrypted local profile. Manual HELBLOX updates only.","Profil local chiffré. Les mises à jour de HELBLOX sont manuelles."),
("Launch interval","Intervalle entre demandes de lancement"),
("Outer size of visible windows. Set FPS and quality in Roblox. No forced memory paging.",
 "Taille extérieure des fenêtres visibles. Les FPS et la qualité restent gérés par le client officiel. Aucun déplacement forcé de pages mémoire."),
("Multi Roblox   /   Two accounts validated locally. Verify in-game presence, not just the number of windows.",
 "Multi Roblox   /   Validation locale : deux comptes. Vérifiez la présence en jeu, pas seulement le nombre de fenêtres."),
("In Accounts, use Ctrl or Shift to select profiles, then choose the destination. Roblox checks require manual action.",
 "Dans Comptes, sélectionnez les profils avec Ctrl ou Maj puis choisissez la destination. Les vérifications Roblox sont manuelles."),
("Per-account monitoring   ·   Stop monitoring before leaving a game intentionally. Stop All does not close clients.",
 "Surveillance par compte   ·   Arrêtez la surveillance avant de quitter volontairement une partie. Tout arrêter ne ferme pas les clients."),
("Choose a new file name.","Choisissez un nouveau nom de fichier."),
("Unable to write.","Écriture impossible."),("Invalid or inaccessible appearance file.","Fichier d’apparence invalide ou inaccessible."),
("Choose a new writable file.","Choisissez un nouveau fichier accessible."),
("GPL-3.0 license","Licence GPL-3.0"),
]
WORDS={text:pair for pair in PAIRS for text in pair}


class Language(QObject):
    def __init__(self,english):
        super().__init__(QApplication.instance())
        self.english=english
        self.busy=False
        QApplication.instance().installEventFilter(self)

    def text(self,s):
        if not s:
            return s
        if s.startswith("Custom\n") or s.startswith("Personnalisé\n"):
            return self.text("Custom")+"\n"+s.split("\n",1)[1]
        if s.startswith("e.g. ") or s.startswith("ex. "):
            return ("e.g. " if self.english else "ex. ")+s.split(" ",1)[1]
        if s.startswith("HELBLOX    /    "):
            return "HELBLOX    /    "+self.text(s.split("    /    ",1)[1])
        if s in WORDS:
            return WORDS[s][0 if self.english else 1]
        if not self.english:
            for pattern,translation in (
                (r"Remove account '(.+)'\? This cannot be undone.", "Supprimer le compte « {} » ? Cette action est irréversible."),
                (r"Remove (\d+) accounts\? This cannot be undone.", "Supprimer {} comptes ? Cette action est irréversible."),
                (r"Remove auto-rejoin for '(.+)'\?", "Désactiver la reconnexion pour « {} » ?"),
                (r"Delete group '(.+)'\?\nAccounts in this group will become ungrouped.", "Supprimer le groupe « {} » ? Les comptes seront conservés sans groupe.")):
                found=re.fullmatch(pattern,s)
                if found:
                    return translation.format(found[1])
            match=re.fullmatch(r"Launch (.+?) for (.+)\?",s,re.S)
            if match:
                return f"Lancer {self.text(match[1])} pour {match[2]} ?"
            match=re.fullmatch(r"Launch (.+?) for (\d+) accounts:\n(.*)",s,re.S)
            if match:
                return f"Lancer {self.text(match[1])} pour {match[2]} comptes :\n{match[3]}"
        return s

    def translate(self,obj):
        if isinstance(obj,QMessageBox):
            obj.setWindowTitle(self.text(obj.windowTitle()))
            obj.setText(self.text(obj.text()))
            obj.setInformativeText(self.text(obj.informativeText()))
            for btn in obj.buttons():
                btn.setText(self.text(btn.text().replace("&","")))
        elif isinstance(obj,QDialog):
            obj.setWindowTitle(self.text(obj.windowTitle()))
        elif isinstance(obj,QMenu):
            for action in obj.actions():
                if not action.data() and not action.isCheckable():
                    action.setText(self.text(action.text()))
        elif isinstance(obj,QLineEdit):
            obj.setPlaceholderText(self.text(obj.placeholderText()))
        elif isinstance(obj,QComboBox) and not obj.isEditable() and obj.count() and obj.itemText(0) in ("Local canvas only · clicks, movement and arrows · no external input","Zone locale uniquement · clics, mouvements et flèches · aucune saisie externe","Join a place","Rejoindre un lieu","Full effects","Effets complets","All displays","Tous les écrans"):
            with QSignalBlocker(obj):
                for i in range(obj.count()):
                    obj.setItemText(i,self.text(obj.itemText(i)))
        elif isinstance(obj,QListWidget):
            for i in range(obj.count()):
                item=obj.item(i)
                if item.text().startswith(("No accounts","No Auto Hide","Aucun compte")):
                    item.setText(self.text(item.text()))
        elif isinstance(obj,(QAbstractButton,QLabel)):
            old=obj.text()
            new=self.text(old)
            if new!=old:
                obj.setText(new)

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.Show and not self.busy:
            self.busy=True
            try:
                self.translate(obj)
            finally:
                self.busy=False
        return False

