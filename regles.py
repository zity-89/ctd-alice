# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Florent « fls » Sautour et Sébastien « sebthar » Tharaud
#
#   ____ _____ ____
#  / ___|_   _|  _ \
# | |     | | | | | |
# | |___  | | | |_| |
#  \____| |_| |____/    Cyber Tower Defense
#
# Des paquets malveillants arrivent d'Internet et veulent atteindre ton serveur.
# Pose des défenses le long du câble pour les bloquer.
#
# C'est TOI qui écris les règles du jeu : tout se passe dans ce fichier.
# Pour jouer : lance ce fichier (F5 dans Thonny).
#   1 à 6 (ou clic sur un bouton en bas) : choisir une défense, puis clic sur une case pour la poser
#   clic droit : annuler le choix
#   clic sur une défense posée : l'améliorer (A ou B) ou la vendre (V)
#   Espace : lancer la première vague (les suivantes s'enchaînent seules)
#   F : accélérer     R : rejouer     Échap : quitter
#   F11 : plein écran ou fenêtre

from engine import envoyer, pause, afficher, creer_paquet, creer_defense, creer_amelioration, lancer   # ne touche pas à cette ligne


# =============================================================================
#  ZONE 1 : LES RÉGLAGES (des variables)
# =============================================================================

# --- La partie ---
plein_ecran = True          # True : le jeu s'ouvre en plein écran ; False : dans une fenêtre
credits_depart = 200        # crédits pour acheter tes premières défenses
vie_serveur = 30            # si elle tombe à 0, le serveur est compromis
nombre_vagues = 20          # vagues à tenir pour gagner (0 = mode survie : vagues sans fin, record à battre)
difficulte = "normal"       # "facile", "normal", "difficile" ou "tres difficile" (un record pour chaque niveau)
survie_renfort = 15         # mode survie : % de vie gagné par les paquets à chaque vague
delai_entre_paquets = 0.8   # secondes entre deux paquets d'une vague

# --- Les paquets malveillants ---
# vie : points de vie     vitesse : pixels par seconde
# attaque : vie retirée au serveur s'il passe     recompense : crédits s'il est bloqué
# couleurs possibles : "rouge" "orange" "jaune" "vert" "cyan" "bleu" "violet" "rose" "blanc" "gris"

spam_vie = 30
spam_vitesse = 130
spam_attaque = 1
spam_recompense = 4
spam_couleur = "jaune"

ver_vie = 45
ver_vitesse = 150
ver_attaque = 2
ver_recompense = 5
ver_couleur = "vert"

virus_vie = 120
virus_vitesse = 70
virus_attaque = 3
virus_recompense = 10
virus_couleur = "rouge"

rancongiciel_vie = 600
rancongiciel_vitesse = 45
rancongiciel_attaque = 10
rancongiciel_recompense = 60
rancongiciel_couleur = "violet"

# --- Les défenses ---
# prix : en crédits     degats : par tir     portee : en pixels (une case = 64)
# cadence : tirs par seconde     ralentissement : 0.5 = le paquet touché va 2 fois moins vite
# firewall : filtre les paquets     antivirus : analyse et détruit
# honeypot : un leurre qui attire les paquets et les retient (il les ralentit)

firewall_prix = 55
firewall_degats = 10
firewall_portee = 140
firewall_cadence = 1.5
firewall_couleur = "orange"

antivirus_prix = 90
antivirus_degats = 50
antivirus_portee = 170
antivirus_cadence = 0.6
antivirus_couleur = "cyan"

honeypot_prix = 45
honeypot_degats = 2
honeypot_portee = 120
honeypot_cadence = 2
honeypot_ralentissement = 0.5
honeypot_couleur = "bleu"


# =============================================================================
#  ZONE 2 : LES ÉVÉNEMENTS (des conditions : if, elif, else)
# =============================================================================
# Le jeu appelle ces blocs tout seul quand il se passe quelque chose.
# Tu modifies ce qu'il y a DANS chaque bloc. Garde la ligne return à la fin.
# afficher("texte") : écrit un message en haut de l'écran ; afficher("texte", "danger") : en rouge,
#                     afficher("texte", "info") : en bleu
# envoyer("ver")    : dans quand_paquet_touche et quand_paquet_bloque, le paquet
#                     apparaît là où se trouvait le paquet touché ou bloqué

# Une défense touche un paquet.
#   defense : "firewall", "antivirus", "honeypot", ou l'identifiant d'une défense que tu as créée
#   paquet  : "spam", "ver", "virus", "rancongiciel", ou l'identifiant d'un paquet que tu as créé
#   degats  : les dégâts prévus dans les réglages
def quand_paquet_touche(defense, paquet, degats):
    if defense == "antivirus" and paquet == "virus":
        degats = degats * 2
    elif defense == "firewall" and paquet == "virus":
        degats = degats / 2
    elif defense == "firewall" and paquet == "chiffre":
        degats = 0
    return degats


# Un paquet est bloqué (sa vie tombe à 0).
#   recompense : les crédits prévus dans les réglages
def quand_paquet_bloque(paquet, recompense):
    return recompense


# Une vague commence.
#   numero : le numéro de la vague
#   on renvoie les crédits donnés au début de la vague (0 = rien)
def quand_vague_commence(numero):
    credits = 0
    if numero % 3 == 0:
        afficher("Attaque DDoS!", "danger")
        for i in range(10):
            envoyer("spam")
        credits = 20
    return credits

def quand_vague_finie(numero, vie):
    if vie == vie_serveur:
        bonus = 30
    elif vie >= 10:
        bonus = 15
    else:
        bonus = 0
    return bonus


# =============================================================================
#  ZONE 3 : LES VAGUES (des boucles : for, while)
# =============================================================================
# envoyer("spam") : envoie un paquet     pause(2) : attend 2 secondes
# afficher("Attention !") : affiche un message à ce moment de la vague
#   numero : le numéro de la vague (1, 2, 3...)

def vague(numero):
    for i in range(4 + numero):
        envoyer("spam")
    if numero >= 3:
        pause(2)
        for i in range(numero - 1):
            envoyer("ver")
    if numero >= 5:
        pause(2)
        budget = numero * 10
        while budget >= 20:
            envoyer("virus")
            budget = budget - 20
    if numero == nombre_vagues:
        pause(3)
        afficher("Alerte : rançongiciel détecté !")
        envoyer("rancongiciel")

    if numero >= 4:
        for i in range(numero // 2):
            envoyer("ver")
    if numero >= 6:
        envoyer("chiffre")


# =============================================================================
#  ZONE 4 : TES CRÉATIONS (des appels de fonction)
# =============================================================================
# Crée autant de paquets (6 au plus) et de défenses (3 au plus) que tu veux.
#
# Un paquet malveillant : envoie-le ensuite dans vague() avec envoyer("identifiant")
#   creer_paquet("identifiant", nom="...", vie=..., vitesse=..., attaque=..., recompense=...,
#                couleur="...", forme="...")
#   formes : "enveloppe" "ver" "virus" "cadenas" "bombe"
#
# Une défense : elle apparaît en bas de l'écran, sur la touche suivante (4, 5, 6)
#   creer_defense("identifiant", nom="...", prix=..., degats=..., portee=..., cadence=...,
#                 ralentissement=..., couleur="...", forme="...")
#   formes : "bouclier" "viseur" "pot" "sablier" "antenne" "tourelle"
#   ralentissement est facultatif (0 = ne ralentit pas)
#
# Les améliorations de ta défense : deux voies, "A" et "B" ; le joueur en choisit une, sur 2 niveaux
#   creer_amelioration("identifiant de ta défense", "A", nom="...", prix=..., degats=...)
#   les nombres sont des BONUS, ajoutés aux réglages de ta défense à chaque niveau :
#   degats, portee, cadence, ralentissement, cibles (nombre de paquets touchés à chaque tir)
#   le niveau 2 coûte deux fois le prix et ajoute encore le même bonus
#   écris-les après creer_defense ; les défenses de départ ont déjà les leurs
#
# L'identifiant s'écrit en minuscules, sans espace ni accent : c'est le nom que le jeu utilise
# dans envoyer() et dans les événements. Le nom, lui, est celui affiché à l'écran.
#
# Exemple : enlève le # au début de la ligne pour l'essayer.
# creer_paquet("cheval", nom="Cheval de Troie", vie=80, vitesse=90, attaque=4, recompense=12, couleur="rose", forme="bombe")


creer_defense("ids", nom="Sonde IDS", prix=70, degats=10, portee=150, cadence=2, couleur="blanc", forme="antenne")
creer_amelioration("ids", "A", nom="Sonde rapide", prix=50, cadence=1)
creer_amelioration("ids", "B", nom="Sonde longue portee", prix=45, portee=60)
creer_amelioration("ids", "A", nom="Sonde rapide", prix=50, cadence=1)
creer_amelioration("ids", "B", nom="Sonde longue portee", prix=45, portee=60)
lancer(globals())   # ne touche pas à cette ligne : elle lance le jeu
creer_paquet("chiffre", nom="Paquet chiffr\u00e9", vie=80, vitesse=90, attaque=4, recompense=12, couleur="rose", forme="cadenas")




