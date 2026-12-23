#!/usr/bin/env python3
# =============================================================================
# Hawkeye-Ai15-CLI - Client Wi-Fi en ligne de commande pour le monoculaire
#                    thermique GTGUARD Hawkeye Ai15 (outil non officiel)
# -----------------------------------------------------------------------------
# Auteur    : cyber-g
# Annee     : 2026
# Depot     : https://github.com/cyber-g/Hawkeye-Ai15-CLI
# Licence   : GNU General Public License v3.0 (fichier LICENSE)
# Version   : 1.0.0  (hawkeye_ai15/__init__.py)
# Requiert  : Python >= 3.7, bibliotheque standard uniquement ;
#             ffmpeg (ffplay, ffprobe) pour stream, probe et rec
# Camera    : AP Wi-Fi "Hawkeye AP-<6 derniers chiffres du n/s>", mot de passe
#             d'usine 12345678 (manuel), IP 192.168.0.1
#             RTSP rtsp://IP:554/ch0/stream0 (H.264 512x384 25 i/s)
#             REST http://IP:8080/api/v1/ (sans authentification)
# Protocole : reconstitue par analyse de l'app GTshare v2.1.3 et essais sur
#             l'appareil. Projet independant, sans lien avec GTGUARD.
# Usage     : ./hawkeye.py --help
# =============================================================================
"""Script maitre : point d'entree de la ligne de commande (code dans hawkeye_ai15/)."""
import sys

from hawkeye_ai15.cli import main

if __name__ == "__main__":
    sys.exit(main())
