# SPDX-License-Identifier: GPL-3.0-or-later
"""CTD v2 — palette et tokens (direction C « écran de supervision », fond « carte électronique »).

Source unique de vérité des couleurs et des mesures. Valeurs (R, G, B) ou (R, G, B, A) ; hexadécimal en commentaire.
Toutes les mesures sont en px du MONDE (1920 × 1080) ; à l'écran, multiplier par k = min(L / 1920, H / 1080).
Contenu sous CC BY-NC-SA 4.0, code sous GPL-3.0.
"""


def _hex(h, a=None):
    h = h.lstrip("#")
    rgb = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return rgb + (a,) if a is not None else rgb


# 1. Les 10 couleurs du jeu (multiplient le calque « corps ») — inchangées depuis la V1
COULEURS = {
    "rouge":  _hex("#FF4F4F"), "orange": _hex("#FF8C2E"), "jaune":  _hex("#FFD84A"),
    "vert":   _hex("#4BDB6A"), "cyan":   _hex("#33E0E0"), "bleu":   _hex("#4A8CFF"),
    "violet": _hex("#A870FF"), "rose":   _hex("#FF70C8"), "blanc":  _hex("#F4F7FC"),
    "gris":   _hex("#98A3B6"),
}

# 2. Tokens de ce que le moteur dessine lui-même (le reste est dans les PNG)
T = {
    # Plateau (référence : déjà dans tuiles/tuile-fond-*.png)
    "plateau.fond":            _hex("#080F1F"),
    "plateau.piste":           _hex("#121D3C"),
    "plateau.via":             _hex("#1C2C58"),
    "plateau.pad":             _hex("#17244A"),
    "plateau.serigraphie":     _hex("#19295A"),
    # Câble néon (référence : déjà dans tuiles/tuile-cable-*.png)
    "cable.neon":              _hex("#5D72FF"),
    "cable.comete":            _hex("#C9D2FF"),

    # Défense en main : cases libres soulignées, case survolée
    "case.libre":              _hex("#4A62C8", 62),    # contour 1,5 px, carré 38 × 38 arrondi 7, centré dans la case
    "case.valide":             _hex("#3DDC84", 56),
    "case.valide.bord":        _hex("#3DDC84", 220),
    "case.interdite":          _hex("#FF4D5E", 60),
    "case.interdite.bord":     _hex("#FF4D5E", 225),
    "portee.fond.alpha":       33,                     # couleur de la défense
    "portee.bord.alpha":       155,
    "fantome.alpha":           150,                    # défense en main, sur la case survolée

    # Paquets
    "paquet.vie.fond":         _hex("#04070F", 215),
    "paquet.vie.pleine":       _hex("#3DDC84"),
    "paquet.vie.basse":        _hex("#FF4D5E"),        # sous 35 %

    # Tir (couleur de la défense)
    "tir.coeur.largeur":       4,
    "tir.halo.largeur":        11,
    "tir.halo.alpha":          80,
    "tir.filet":               _hex("#FFFFFF"),        # filet central de 1,5 px

    # Serveur
    "voyant.vert":             _hex("#3DDC84"),
    "voyant.rouge":            _hex("#FF4D5E"),
    "voyant.halo.alpha":       70,
    "serveur.flash":           _hex("#FF4D5E", 150),

    # Étiquettes du plateau
    "etiquette":               _hex("#9AA8FF"),
    "etiquette.ombre":         _hex("#02040A", 200),

    # Textes
    "texte":                   _hex("#E8ECFA"),
    "texte.doux":              _hex("#97A3C8"),
    "texte.faible":            _hex("#5F6B94"),

    # Barre du bas (cadre 9-slice ui/barre-bas.png)
    "barre.separateur":        _hex("#1A2554"),
    "vie.ok":                  _hex("#3DDC84"),
    "vie.alerte":              _hex("#FFC23D"),        # sous 50 %
    "vie.critique":            _hex("#FF5A5F"),        # sous 25 %
    "vie.jauge.fond":          _hex("#1A2554"),
    "credits":                 _hex("#FFD84A"),
    "vague":                   _hex("#9AA8FF"),
    "bouton.touche.texte":     _hex("#CED6F5"),
    "prix.ok":                 _hex("#E8ECFA"),
    "prix.manque":             _hex("#FF5A5F"),
    "icone.manque.alpha":      115,
    "bouton.choisi.trait":     5,                      # trait sous le bouton choisi, couleur de la défense

    # Bandeaux (cadres ui/alerte*.png)
    "alerte.texte":            _hex("#FFE7B8"),
    "alerte.danger.texte":     _hex("#FFD3D8"),
    "alerte.info.texte":       _hex("#DCE2FF"),

    # Écrans de fin
    "ecran.voile":             _hex("#030713", 215),
    "fin.gagnee":              _hex("#3DDC84"),
    "fin.perdue":              _hex("#FF6B6B"),
    "fin.record":              _hex("#FFD84A"),

    # Écran d'erreur (bleu calme, pas de rouge vif)
    "erreur.fond":             _hex("#060C1A"),
    "erreur.titre":            _hex("#E8ECFA"),
    "erreur.fichier":          _hex("#9AA8FF"),
    "erreur.code.texte":       _hex("#CED6F5"),
    "erreur.code.numero":      _hex("#5F6B94"),
    "erreur.ligne.fond":       _hex("#2B230C"),
    "erreur.ligne.marque":     _hex("#FFC23D"),
    "erreur.message":          _hex("#FFE2A0"),
    "erreur.conseil.titre":    _hex("#4FC79A"),
    "erreur.conseil.texte":    _hex("#C6F2DD"),
}

POLICES = {
    "titre":      "ChakraPetch-Bold.ttf",
    "titre2":     "ChakraPetch-SemiBold.ttf",
    "texte":      "AtkinsonHyperlegible-Regular.ttf",
    "texte.gras": "AtkinsonHyperlegible-Bold.ttf",
    "code":       "AtkinsonHyperlegibleMono-Medium.ttf",
}

# Tailles de texte en px du monde (≥ 18 dans la barre et les bandeaux : 13 px à l'écran à k = 0,71)
TAILLES = {
    "plateau.etiquette": 18, "barre.libelle": 18, "barre.chiffre": 42, "barre.chiffre.suite": 24,
    "bouton.touche": 19, "bouton.prix": 25, "bouton.nom": 22, "barre.aide": 25, "barre.aide2": 21,
    "alerte": 26, "ecran.titre": 64, "ecran.sous_titre": 32, "ecran.texte": 26,
    "erreur.titre": 42, "erreur.intro": 24, "erreur.code": 26, "erreur.message": 28, "erreur.texte": 26,
    "erreur.consigne": 32,
}

GEOMETRIE = {
    "monde": (1920, 1080), "case": 48, "colonnes": 40, "lignes": 20, "barre.hauteur": 120,
    "paquet": 24, "paquet.grand": 32, "defense": 38, "icone.bouton": 28, "cable": 30,
    "serveur": (96, 192), "paquet.vie": (26, 5), "paquet.vie.dy": -23, "paquet.grand.vie.dy": -29,
}
