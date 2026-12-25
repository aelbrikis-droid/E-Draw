// lang.js - Global i18n System

const DICTIONARY = {
    'fr': {
        // Communs
        'nav-accueil': 'Accueil',
        'nav-retour': 'Retour',
        'nav-config': '⚙️ Configuration',
        'nav-history': '🕒 Historique',
        'nav-quit': '✕ Quitter',
        'nav-help': '? Aide',
        'btn-dark': 'Mode Sombre',
        'btn-light': 'Mode Clair',
        
        // Accueil (index.html)
        'home-title': 'Système Traceur à 3 Axes',
        'home-desc': 'Interface de pilotage',
        'home-start': 'COMMENCER',
        'home-card-libre': 'Mode Libre',
        'home-card-libre-desc': 'Dessinez à main levée, générez le G-code instantanément.',
        'home-card-svg': 'Import SVG',
        'home-card-svg-desc': 'Tracez vos créations vectorielles complexes.',
        'home-card-text': 'Saisie Texte',
        'home-card-text-desc': 'Écrivez et la machine reproduira votre écriture.',
        'home-stats-title': 'Statistiques Rapides',
        'home-stat-dist': 'Distance Totale Parcourue',
        'home-stat-proj': 'Projets Réalisés',
        
        // Modes (modes.html)
        'modes-breadcrumb': 'Sélection du Mode',
        'modes-title': 'Choisissez votre mode de travail',
        'modes-sub': 'Sélectionnez le mode adapté à votre tâche de traçage',
        'modes-card-libre': 'Mode Libre',
        'modes-desc-libre': 'Contrôle direct via joystick XYZ. Dessinez librement à l\'écran ou tracez des formes géométriques.',
        'modes-cta-libre': 'Contrôle Manuel',
        'modes-card-text': 'Mode Saisie Texte',
        'modes-desc-text': 'Saisissez du texte au clavier et le système génère automatiquement le G-code et les trajectoires d\'écriture en temps réel.',
        'modes-cta-text': 'Contrôle Clavier',
        'modes-card-svg': 'Mode Import SVG',
        'modes-desc-svg': 'Importez un fichier SVG et le système convertit automatiquement les trajectoires vectorielles en G-code pour le traçage.',
        'modes-cta-svg': 'Contrôle Automatique',
        'modes-card-hist': 'Historique',
        'modes-desc-hist': 'Accédez aux dessins déjà réalisés et relancez facilement leur exécution ou leur modification.',
        'modes-cta-hist': 'Historique de Projet',
        
        // Configuration
        'conf-title': 'Paramètres',
        'conf-sub': 'Configuration de la machine et de l\'application',
        'conf-tab-con': '≈ Connexion',
        'conf-tab-mac': '⊛ Machine',
        'conf-tab-perf': '⚡ Performance',
        'conf-tab-sec': '⊘ Sécurité',
        'conf-tab-ui': '◧ Interface',
        'conf-btn-reset': 'Réinitialiser',
        'conf-btn-save': '💾 Enregistrer et Connecter',
        
        // Config: Connexion
        'conf-conn-title': 'Configuration de la Connexion',
        'conf-conn-desc': 'Paramètres de communication série avec la machine',
        'conf-conn-port': 'Port Série',
        'conf-conn-baud': 'Baud Rate',
        'conf-conn-auto': 'Connexion Automatique',
        'conf-conn-auto-d': 'Se connecter automatiquement au démarrage',
        'conf-conn-re': 'Reconnexion Automatique',
        'conf-conn-re-d': 'Tenter de se reconnecter en cas de perte de connexion',

        // Config: Machine
        'conf-mac-title': 'Configuration de la Machine',
        'conf-mac-desc': 'Paramètres physiques et limites de la machine',
        'conf-mac-xlim': 'Limite X (mm)',
        'conf-mac-ylim': 'Limite Y (mm)',
        'conf-mac-zlim': 'Limite Z (mm)',
        'conf-mac-type': 'Type de Machine',
        'conf-mac-firm': 'Firmware',
        'conf-mac-home': 'Home au Démarrage',
        'conf-mac-home-d': 'Effectuer G28 automatiquement après connexion',

        // Config: Performance
        'conf-perf-title': 'Paramètres de Performance',
        'conf-perf-desc': 'Vitesses et accélérations par défaut',
        'conf-perf-vdef': 'Vitesse par défaut (mm/s)',
        'conf-perf-vdep': 'Vitesse de déplacement (mm/s)',
        'conf-perf-acc': 'Accélération (mm/s²)',
        'conf-perf-jerk': 'Jerk (mm/s)',
        'conf-perf-res': 'Résolution par défaut',

        // Config: Securité
        'conf-sec-title': 'Sécurité',
        'conf-sec-desc': 'Paramètres de sécurité et limites',
        'conf-sec-lim': 'Limites Logicielles',
        'conf-sec-lim-d': 'Empêcher les déplacements au-delà des limites définies',
        'conf-sec-end': 'Vérification des Fins de Course',
        'conf-sec-end-d': 'Vérifier les endstops avant chaque mouvement',
        'conf-sec-emg': 'Confirmation Arrêt d\'Urgence',
        'conf-sec-emg-d': 'Demander confirmation avant d\'arrêter la machine',
        'conf-sec-tout': 'Timeout de Connexion (secondes)',

        // Config: Interface
        'conf-ui-title': 'Interface Utilisateur',
        'conf-ui-desc': 'Personnalisation de l\'interface',
        'conf-theme': 'Thème',
        'conf-lang': 'Langue',
        'conf-notif': 'Notifications',
        'conf-notif-desc': 'Afficher les notifications pour les événements importants',
        'conf-sounds': 'Sons',
        'conf-sounds-desc': 'Émettre un son pour les alertes et confirmations',
        'conf-anim': 'Animations',
        'conf-anim-desc': 'Activer les animations de l\'interface',
        
        // Historique
        'hist-title': 'Historique des Projets',
        'hist-sub': 'Gérez et relancez vos tracés précédents',
        'hist-search': 'Rechercher...',
        'hist-stat-tot': 'Total Projets',
        'hist-stat-comp': 'Complétés',
        'hist-stat-fail': 'Échoués',
        'hist-stat-stop': 'Arrêtés',
        
        // Drawing Modes (Common)
        'draw-btn-save': '💾 Sauvegarder',
        'draw-btn-clear': '✕ Effacer',
        'draw-btn-gcode': '📋 G-code',
        'draw-btn-gen': '⚡ Générer G-Code',
        'draw-format': '📄 Format :',
        
        'draw-panel-rt': 'Visualisation Temps Réel',
        'draw-panel-dist': 'Distance',
        'draw-panel-cmds': 'Lignes GC',
        'draw-panel-conn': 'Connexion Arduino',
        'draw-panel-gcode': 'G-Code Généré',
        
        'draw-ctrl-start': '▶ Démarrer',
        'draw-ctrl-pause': '⏸ Pause',
        'draw-ctrl-stop': '■ Arrêter',
        'draw-ctrl-origin': '⟳ Origine',
        
        'status-ready': 'PRÊT',
        'status-running': 'EN COURS',
        'status-paused': 'PAUSE',
        'status-done': 'TERMINÉ',
        
        // SVG Mode specific
        'svg-title': 'Import SVG',
        'svg-btn-import': '📥 Importer SVG',
        'svg-opti': 'Optimiser parcours',
        
        // Texte Mode specific
        'txt-title': 'Saisie de Texte',
        
        // Libre Mode specific
        'libre-title': 'Mode Libre',
        
        // Panneaux (Gauche / Droite)
        'panel-joy': 'Joystick XYZ',
        'panel-jog': 'Pas Jog (mm)',
        'panel-dep': 'Déplacement XY',
        'panel-axez': 'Axe Z',
        'panel-setxy': '🎯 Set XY=0',
        'panel-setz': '🎯 Set Z=0',
        'panel-setxy-title': 'Définit la position actuelle comme point de départ (0,0) du dessin',
        'panel-setz-title': 'Descendez jusqu\'au contact, puis cliquez ici',
        'panel-pos': 'Position Temps Réel',
        'panel-speed': 'Vitesse & Tracé',
        'panel-speed-lbl': 'Vitesse de tracé (mm/s)',
        
        // Modals (Aide, A Propos, Quitter)
        'modal-close': '✕',
        'modal-cancel': 'Annuler',
        'modal-confirm': 'Confirmer',
        
        // Aide Modal
        'aide-title': 'Guide d\'utilisation',
        'aide-libre-title': 'Mode Libre :',
        'aide-libre-desc': 'Utilisez le joystick virtuel XY ainsi que les commandes Z pour déplacer le traceur manuellement et dessiner librement sur le plan de travail. Vous pouvez également tracer des formes géométriques prédéfinies et ajuster la vitesse de déplacement.',
        'aide-txt-title': 'Mode Saisie Texte :',
        'aide-txt-desc': 'Saisissez du texte au clavier et le système génère automatiquement les trajectoires et le G-code nécessaires pour reproduire l\'écriture en temps réel.',
        'aide-svg-title': 'Mode Import SVG :',
        'aide-svg-desc': 'Importez un fichier SVG créé avec Inkscape et le système convertit automatiquement les trajectoires vectorielles en G-code pour le traçage.',
        'aide-hist-title': 'Mode Historique :',
        'aide-hist-desc': 'Accédez aux dessins déjà réalisés afin de relancer rapidement leur exécution ou de modifier les anciens projets enregistrés.',
        'aide-btn-close': 'Fermer',
        
        // A Propos Modal
        'apropos-btn': 'À PROPOS',
        'apropos-title': 'À Propos du Système',
        'apropos-proj': 'Projet',
        'apropos-ver': 'Version',
        'apropos-inst': 'Institution',
        'apropos-desc': 'Interface de pilotage pour système de traçage à 3 axes — EMINES Ben Guérir (UM6P).',
        'apropos-spec': 'Spécifications Fonctionnelles',
        'apropos-th-id': 'ID',
        'apropos-th-crit': 'Critère',
        'apropos-th-desc': 'Description',
        'apropos-th-val': 'Valeur',
        'apropos-th-unit': 'Unité',
        'apropos-th-flex': 'Flex.',
        
        // Quitter Modal
        'quit-title': 'Quitter',
        'quit-desc': 'Voulez-vous vraiment quitter l\'application ?'
    },
    'en': {
        // Communs
        'nav-accueil': 'Home',
        'nav-retour': 'Back',
        'nav-config': '⚙️ Configuration',
        'nav-history': '🕒 History',
        'nav-quit': '✕ Quit',
        'nav-help': '? Help',
        'btn-dark': 'Dark Mode',
        'btn-light': 'Light Mode',
        
        // Home
        'home-title': '3-Axis Plotter System',
        'home-desc': 'Control Interface',
        'home-start': 'START',
        'home-card-libre': 'Free Mode',
        'home-card-libre-desc': 'Draw freehand, generate G-code instantly.',
        'home-card-svg': 'SVG Import',
        'home-card-svg-desc': 'Plot your complex vector creations.',
        'home-card-text': 'Text Input',
        'home-card-text-desc': 'Write text and the machine reproduces it.',
        'home-stats-title': 'Quick Stats',
        'home-stat-dist': 'Total Distance Travelled',
        'home-stat-proj': 'Projects Completed',
        
        // Modes (modes.html)
        'modes-breadcrumb': 'Mode Selection',
        'modes-title': 'Choose Your Work Mode',
        'modes-sub': 'Select the mode suited to your plotting task',
        'modes-card-libre': 'Free Mode',
        'modes-desc-libre': 'Direct control via XYZ joystick. Draw freely on screen or plot geometric shapes.',
        'modes-cta-libre': 'Manual Control',
        'modes-card-text': 'Text Input Mode',
        'modes-desc-text': 'Enter text via keyboard and the system automatically generates G-code and writing trajectories in real-time.',
        'modes-cta-text': 'Keyboard Control',
        'modes-card-svg': 'SVG Import Mode',
        'modes-desc-svg': 'Import an SVG file and the system automatically converts vector paths into G-code for plotting.',
        'modes-cta-svg': 'Automatic Control',
        'modes-card-hist': 'History',
        'modes-desc-hist': 'Access previously drawn projects and easily relaunch their execution or modification.',
        'modes-cta-hist': 'Project History',
        
        // Config
        'conf-title': 'Settings',
        'conf-sub': 'Machine and application configuration',
        'conf-tab-con': '≈ Connection',
        'conf-tab-mac': '⊛ Machine',
        'conf-tab-perf': '⚡ Performance',
        'conf-tab-sec': '⊘ Security',
        'conf-tab-ui': '◧ Interface',
        'conf-btn-reset': 'Reset',
        'conf-btn-save': '💾 Save & Connect',
        
        // Config: Connexion
        'conf-conn-title': 'Connection Configuration',
        'conf-conn-desc': 'Serial communication parameters',
        'conf-conn-port': 'Serial Port',
        'conf-conn-baud': 'Baud Rate',
        'conf-conn-auto': 'Auto-Connect',
        'conf-conn-auto-d': 'Connect automatically on startup',
        'conf-conn-re': 'Auto-Reconnect',
        'conf-conn-re-d': 'Attempt to reconnect on connection loss',

        // Config: Machine
        'conf-mac-title': 'Machine Configuration',
        'conf-mac-desc': 'Physical parameters and machine limits',
        'conf-mac-xlim': 'X Limit (mm)',
        'conf-mac-ylim': 'Y Limit (mm)',
        'conf-mac-zlim': 'Z Limit (mm)',
        'conf-mac-type': 'Machine Type',
        'conf-mac-firm': 'Firmware',
        'conf-mac-home': 'Home on Startup',
        'conf-mac-home-d': 'Automatically perform G28 after connection',

        // Config: Performance
        'conf-perf-title': 'Performance Settings',
        'conf-perf-desc': 'Default speeds and accelerations',
        'conf-perf-vdef': 'Default Speed (mm/s)',
        'conf-perf-vdep': 'Travel Speed (mm/s)',
        'conf-perf-acc': 'Acceleration (mm/s²)',
        'conf-perf-jerk': 'Jerk (mm/s)',
        'conf-perf-res': 'Default Resolution',

        // Config: Securité
        'conf-sec-title': 'Security',
        'conf-sec-desc': 'Security settings and limits',
        'conf-sec-lim': 'Soft Limits',
        'conf-sec-lim-d': 'Prevent movements beyond defined limits',
        'conf-sec-end': 'Endstop Verification',
        'conf-sec-end-d': 'Check endstops before every movement',
        'conf-sec-emg': 'Emergency Stop Confirmation',
        'conf-sec-emg-d': 'Ask for confirmation before stopping machine',
        'conf-sec-tout': 'Connection Timeout (seconds)',

        // Config: Interface
        'conf-ui-title': 'User Interface',
        'conf-ui-desc': 'Interface Customization',
        'conf-theme': 'Theme',
        'conf-lang': 'Language',
        'conf-notif': 'Notifications',
        'conf-notif-desc': 'Show notifications for important events',
        'conf-sounds': 'Sounds',
        'conf-sounds-desc': 'Play sound for alerts and confirmations',
        'conf-anim': 'Animations',
        'conf-anim-desc': 'Enable interface animations',
        
        // History
        'hist-title': 'Project History',
        'hist-sub': 'Manage and relaunch your previous plots',
        'hist-search': 'Search...',
        'hist-stat-tot': 'Total Projects',
        'hist-stat-comp': 'Completed',
        'hist-stat-fail': 'Failed',
        'hist-stat-stop': 'Stopped',
        
        // Drawing Modes (Common)
        'draw-btn-save': '💾 Save',
        'draw-btn-clear': '✕ Clear',
        'draw-btn-gcode': '📋 G-code',
        'draw-btn-gen': '⚡ Generate G-Code',
        'draw-format': '📄 Format :',
        
        'draw-panel-rt': 'Real-Time Visualization',
        'draw-panel-dist': 'Distance',
        'draw-panel-cmds': 'GC Lines',
        'draw-panel-conn': 'Arduino Connection',
        'draw-panel-gcode': 'Generated G-Code',
        
        'draw-ctrl-start': '▶ Start',
        'draw-ctrl-pause': '⏸ Pause',
        'draw-ctrl-stop': '■ Stop',
        'draw-ctrl-origin': '⟳ Origin',
        
        'status-ready': 'READY',
        'status-running': 'RUNNING',
        'status-paused': 'PAUSED',
        'status-done': 'FINISHED',
        
        // SVG
        'svg-title': 'SVG Import',
        'svg-btn-import': '📥 Import SVG',
        'svg-opti': 'Optimize path',
        
        // Text
        'txt-title': 'Text Input',
        
        // Libre
        'libre-title': 'Free Mode',
        
        // Panneaux (Gauche / Droite)
        'panel-joy': 'XYZ Joystick',
        'panel-jog': 'Jog Step (mm)',
        'panel-dep': 'XY Movement',
        'panel-axez': 'Z Axis',
        'panel-setxy': '🎯 Set XY=0',
        'panel-setz': '🎯 Set Z=0',
        'panel-setxy-title': 'Sets the current position as the drawing starting point (0,0)',
        'panel-setz-title': 'Lower until contact, then click here',
        'panel-pos': 'Real-Time Position',
        'panel-speed': 'Speed & Plot',
        'panel-speed-lbl': 'Plotting Speed (mm/s)',
        
        // Modals (Aide, A Propos, Quitter)
        'modal-close': '✕',
        'modal-cancel': 'Cancel',
        'modal-confirm': 'Confirm',
        
        // Aide Modal
        'aide-title': 'User Guide',
        'aide-libre-title': 'Free Mode:',
        'aide-libre-desc': 'Use the virtual XY joystick and Z controls to manually move the plotter and draw freely on the workspace. You can also plot predefined geometric shapes and adjust the movement speed.',
        'aide-txt-title': 'Text Input Mode:',
        'aide-txt-desc': 'Enter text using the keyboard and the system automatically generates the trajectories and G-code needed to reproduce the writing in real-time.',
        'aide-svg-title': 'SVG Import Mode:',
        'aide-svg-desc': 'Import an SVG file created with Inkscape and the system automatically converts the vector paths into G-code for plotting.',
        'aide-hist-title': 'History Mode:',
        'aide-hist-desc': 'Access previously drawn projects to quickly relaunch their execution or modify saved past projects.',
        'aide-btn-close': 'Close',
        
        // A Propos Modal
        'apropos-btn': 'ABOUT',
        'apropos-title': 'About the System',
        'apropos-proj': 'Project',
        'apropos-ver': 'Version',
        'apropos-inst': 'Institution',
        'apropos-desc': 'Control interface for a 3-axis plotting system — EMINES Ben Guerir (UM6P).',
        'apropos-spec': 'Functional Specifications',
        'apropos-th-id': 'ID',
        'apropos-th-crit': 'Criteria',
        'apropos-th-desc': 'Description',
        'apropos-th-val': 'Value',
        'apropos-th-unit': 'Unit',
        'apropos-th-flex': 'Flex.',
        
        // Quitter Modal
        'quit-title': 'Quit',
        'quit-desc': 'Do you really want to quit the application?'
    }
};

function applyGlobalLanguage() {
    const lang = localStorage.getItem('lang') || 'fr';
    const dict = DICTIONARY[lang] || DICTIONARY['fr'];
    const isDark = document.body.classList.contains('dark');
    
    document.querySelectorAll('[data-i18n]').forEach(el => {
        const key = el.getAttribute('data-i18n');
        // Skip the dark toggle label — handled separately below
        if (key === 'btn-dark') return;
        if (dict[key]) {
            if (el.tagName === 'INPUT' && el.type === 'text') {
                if (el.placeholder) el.placeholder = dict[key];
            } else {
                el.textContent = dict[key];
            }
        }
    });

    // Handle dark mode toggle button (icon + label)
    const modeIcon  = document.getElementById('modeIcon');
    const modeLabel = document.getElementById('modeLabel');
    if (modeIcon)  modeIcon.textContent  = isDark ? '☀️' : '🌙';
    if (modeLabel) modeLabel.textContent = isDark ? dict['btn-light'] : dict['btn-dark'];

    window.dispatchEvent(new CustomEvent('languageChanged', { detail: lang }));
}

// Ensure language applies on DOM load
window.addEventListener('DOMContentLoaded', applyGlobalLanguage);

// setupLang: no override needed — applyGlobalLanguage (called inside toggleDark) handles the button
function setupLang() {}
window.addEventListener('DOMContentLoaded', setupLang);
