# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Florent « fls » Sautour et Sébastien « sebthar » Tharaud
#
# CTD (Cyber Tower Defense) : dessin du jeu, identité visuelle v2 « écran de supervision » sur fond
# « carte électronique » (handoff Claude Design, rendu de référence adapté au moteur).
# Tu n'as pas besoin de lire ce fichier : tout ce que tu changes est dans regles.py.
#
# Two renderers share this class:
#   - the INTERFACE (bar, banners, panels, screens) works in world px (1920 x 1080), scale k;
#   - the BOARD works in design units, where a cell is 48 (the design was drawn for 48 px cells): the game's
#     cells are 64 world px, so the engine creates it with the scale k x 64/48 and gives it coordinates x 48/64.
# Pieces come from the x2 files when the scale is above 1 (x1 otherwise), tinted, resized once and cached.

import json
import math
import os
import random

import pygame

from .palette import COULEURS, T, POLICES, TAILLES, GEOMETRIE

ICI = os.path.dirname(os.path.abspath(__file__))
CASE = GEOMETRIE["case"]          # 48: a cell in design units
COLS, LIGNES = 30, 15             # the game's board (cells of 64 world px)
MONDE_L, MONDE_H = GEOMETRIE["monde"]
BARRE_Y = MONDE_H - GEOMETRIE["barre.hauteur"]   # 960, world px
META = json.load(open(os.path.join(ICI, "sprites", "meta.json"), encoding="utf-8"))
MARGES = json.load(open(os.path.join(ICI, "ui", "neuf-cases.json"), encoding="utf-8"))["cadres"]
# The beam: thin light streaks running along the cable, drawn by the engine (smooth at any frame rate).
# Design units (cell = 48): speed per second, gap between two streaks, length of a streak.
FAISCEAU = {"vitesse": 330, "ecart": 150, "longueur": 26, "coeur": 0.9, "halo": 2.4,
            "couleur.halo": (64, 84, 190), "couleur.coeur": (214, 222, 255), "couleur.tete": (255, 255, 255)}
FOND_VOILE = 48  # 0-255: how much the circuit board drawings are toned down (fls: "juste un poil" less visible)
# Banners of the waves, by threat: (frame fill, border, text)
MENACES = {"menace-jaune": ((34, 28, 6, 235), COULEURS["jaune"], (255, 236, 170)),
           "menace-orange": ((38, 20, 6, 235), COULEURS["orange"], (255, 214, 176)),
           "menace-rouge": ((42, 8, 12, 238), COULEURS["rouge"], (255, 206, 210)),
           "menace-noir": ((0, 0, 0, 245), (235, 238, 248), (255, 255, 255))}


def rgb(couleur):
    """A colour of the game, given by its name ("cyan") or its (R, G, B) value."""
    return COULEURS[couleur] if isinstance(couleur, str) else tuple(couleur)[:3]


def _nombre(n):
    """A number for the screen: 12, not 12.0."""
    return str(int(n)) if isinstance(n, (int, float)) and n == int(n) else f"{n:.1f}"


class Rendu:
    """Draws the game at scale k (the board renderer gets k x 64/48, see the top of this file)."""
    def __init__(self, k):
        self.k = k
        self.ech = 2 if k > 1 else 1
        self._png, self._cache, self._pol, self._plateau = {}, {}, {}, {}

    # ------------------------------------------------------------ tools
    def s(self, v):
        """World (or design) units -> screen pixels."""
        return int(round(v * self.k))

    def png(self, dossier, nom):
        """A PNG of the design, at x1 or x2 depending on the scale, loaded once."""
        cle = (dossier, nom)
        if cle not in self._png:
            self._png[cle] = pygame.image.load(os.path.join(ICI, dossier, f"x{self.ech}", nom + ".png")).convert_alpha()
        return self._png[cle]

    def a_echelle(self, surf, taille=None):
        """Resizes a PNG to its size on screen (its size in the world x k)."""
        if taille is None:
            w, h = surf.get_size()
            taille = (max(1, round(w / self.ech * self.k)), max(1, round(h / self.ech * self.k)))
        return surf if surf.get_size() == taille else pygame.transform.smoothscale(surf, taille)

    def image(self, dossier, nom, taille=None):
        """A PNG at its size on screen, cached."""
        cle = ("img", dossier, nom, taille)
        if cle not in self._cache:
            self._cache[cle] = self.a_echelle(self.png(dossier, nom), taille)
        return self._cache[cle]

    def teinte(self, nom, couleur, facteur=1.0):
        """A tinted sprite (body x colour, details on top), at its size on screen, cached."""
        couleur = rgb(couleur)
        cle = ("teinte", nom, couleur, facteur)
        if cle not in self._cache:
            surf = self.png("sprites", nom + "-corps").copy()
            surf.fill(couleur + (255,), special_flags=pygame.BLEND_RGBA_MULT)
            surf.blit(self.png("sprites", nom + "-details"), (0, 0))
            w, h = surf.get_size()
            self._cache[cle] = self.a_echelle(surf, (max(1, round(w / self.ech * self.k * facteur)),
                                                    max(1, round(h / self.ech * self.k * facteur))))
        return self._cache[cle]

    def centre(self, ecran, surf, x, y):
        """Draws a surface centred on a point."""
        ecran.blit(surf, surf.get_rect(center=(self.s(x), self.s(y))))

    def police(self, cle, taille):
        """A font of the design at a given size, loaded once."""
        c = (cle, taille)
        if c not in self._pol:
            self._pol[c] = pygame.font.Font(os.path.join(ICI, "polices", POLICES[cle]), max(6, self.s(taille)))
        return self._pol[c]

    def texte(self, ecran, txt, cle, taille, couleur, pos, ancre="topleft", ombre=False):
        """Draws a text (optionally with a shadow); returns its rectangle in world units."""
        f = self.police(cle, taille)
        surf = f.render(txt, True, couleur[:3])
        if len(couleur) == 4:
            surf.set_alpha(couleur[3])
        r = surf.get_rect(**{ancre: (self.s(pos[0]), self.s(pos[1]))})
        if ombre:
            o = f.render(txt, True, T["etiquette.ombre"][:3])
            o.set_alpha(T["etiquette.ombre"][3])
            ecran.blit(o, r.move(0, max(1, self.s(2))))
        ecran.blit(surf, r)
        return pygame.Rect(r.x / self.k, r.y / self.k, r.w / self.k, r.h / self.k)

    def largeur(self, txt, cle, taille):
        """Width of a text, in world units."""
        return self.police(cle, taille).size(txt)[0] / self.k

    def rect_alpha(self, ecran, couleur, rect, rayon=0, epaisseur=0):
        """A translucent rounded rectangle (or its border)."""
        x, y = self.s(rect[0]), self.s(rect[1])
        w, h = max(1, self.s(rect[0] + rect[2]) - x), max(1, self.s(rect[1] + rect[3]) - y)
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(surf, couleur, (0, 0, w, h), max(1, self.s(epaisseur)) if epaisseur else 0,
                         border_radius=self.s(rayon))
        ecran.blit(surf, (x, y))

    def neuf(self, ecran, nom, x, y, w, h):
        """9-slice frame: fixed corners, edges stretched one way, centre both ways."""
        src = self.png("ui", nom)
        m = MARGES[nom]
        sg, sh_, sd, sb = (m[c] * self.ech for c in ("gauche", "haut", "droite", "bas"))
        dg, dh, dd, db = (max(1, self.s(m[c])) for c in ("gauche", "haut", "droite", "bas"))
        sw, shh = src.get_size()
        X, Y = self.s(x), self.s(y)
        W, H = self.s(x + w) - X, self.s(y + h) - Y
        cols = [(0, sg, X, dg), (sg, sw - sg - sd, X + dg, W - dg - dd), (sw - sd, sd, X + W - dd, dd)]
        rows = [(0, sh_, Y, dh), (sh_, shh - sh_ - sb, Y + dh, H - dh - db), (shh - sb, sb, Y + H - db, db)]
        for sx, sww, dx, dw in cols:
            for sy, s_h, dy, d_h in rows:
                if min(sww, s_h, dw, d_h) <= 0:
                    continue
                ecran.blit(pygame.transform.smoothscale(src.subsurface((sx, sy, sww, s_h)), (dw, d_h)), (dx, dy))

    # ------------------------------------------------------------ board (design units, cell = 48)
    def _couche(self, transparente=False):
        """An empty layer as big as the board, at the size of the PNG files."""
        n = CASE * self.ech
        if transparente:
            return pygame.Surface((COLS * n, LIGNES * n), pygame.SRCALPHA).convert_alpha()
        return pygame.Surface((COLS * n, LIGNES * n)).convert()

    def _fini(self, surf):
        """A layer drawn at the size of the PNG files, resized in one go (no seams between tiles)."""
        taille = (self.s(COLS * CASE), self.s(LIGNES * CASE))
        return surf if surf.get_size() == taille else pygame.transform.smoothscale(surf, taille)

    def plateau(self, ecran, trace, temps=0.0, graine=1, decors=()):
        """trace: the cable's cells, from the Internet to the server. Background and cable are built once;
        the beam is drawn on top at every frame (temps, in seconds, moves it)."""
        cle = tuple(trace)
        if cle not in self._plateau:
            n = CASE * self.ech
            fond = self._couche()
            rng = random.Random(graine)
            poids = META["tuile-fond"]["poids"]
            for c in range(COLS):
                for l in range(LIGNES):
                    v = rng.choices(range(len(poids)), poids)[0] + 1
                    tuile = self.png("tuiles", f"tuile-fond-{v}")
                    rot = rng.choice((0, 90, 180, 270))
                    fond.blit(pygame.transform.rotate(tuile, -rot) if rot else tuile, (c * n, l * n))
            for nom, c, l in decors:
                fond.blit(self.png("tuiles", f"tuile-decor-{nom}"), (c * n, l * n))
            voile = pygame.Surface(fond.get_size(), pygame.SRCALPHA)
            voile.fill(T["plateau.fond"] + (FOND_VOILE,))
            fond.blit(voile, (0, 0))
            vus = set()
            for i, case in enumerate(trace):
                nom, _ = tuile_cable(trace, i)
                if case in vus:   # crossing: the cable on top
                    nom = "croisement-dessus-" + ("horizontal" if nom == "horizontal" else "vertical")
                vus.add(case)
                fond.blit(self.png("tuiles", f"tuile-cable-{nom}"), (case[0] * n, case[1] * n))
            self._plateau[cle] = (self._fini(fond), axe_cable(trace))
        fond, axe = self._plateau[cle]
        ecran.blit(fond, (0, 0))
        self.faisceau(ecran, axe, temps)
        c0, l0 = trace[0]
        self.texte(ecran, "INTERNET", "titre2", TAILLES["plateau.etiquette"], T["etiquette"],
                   (c0 * CASE + 6, l0 * CASE - 26), ombre=True)

    def faisceau(self, ecran, axe, temps):
        """Light streaks along the cable's axis (points, cumulative lengths), from the Internet to the server."""
        pts, cumul = axe
        total = cumul[-1]
        F_ = FAISCEAU
        d = (temps * F_["vitesse"]) % F_["ecart"]
        while d < total + F_["longueur"]:
            a, b = max(0.0, d - F_["longueur"]), min(total, d)
            if b > a:
                trait = [(self.s(x), self.s(y)) for x, y in _morceau(pts, cumul, a, b)]
                if len(trait) > 1:
                    pygame.draw.lines(ecran, F_["couleur.halo"], False, trait, max(2, self.s(F_["halo"])))
                    pygame.draw.lines(ecran, F_["couleur.coeur"], False, trait, max(1, self.s(F_["coeur"])))
                    if d <= total:
                        pygame.draw.circle(ecran, F_["couleur.tete"], trait[-1], max(1, self.s(F_["coeur"] * 0.9)))
            d += F_["ecart"]

    def ruine(self, ecran, col, lig, vagues):
        """The cell of a defense destroyed by the APT: a burnt base, buildable again in `vagues` waves."""
        cx, cy = col * CASE + 24, lig * CASE + 24
        octo = [(cx + 20 * math.cos(math.pi / 8 + k * math.pi / 4), cy + 20 * math.sin(math.pi / 8 + k * math.pi / 4))
                for k in range(8)]
        pygame.draw.polygon(ecran, (14, 10, 16), [(self.s(x), self.s(y)) for x, y in octo])
        pygame.draw.polygon(ecran, (120, 40, 48), [(self.s(x), self.s(y)) for x, y in octo], max(1, self.s(1.5)))
        for a, b in (((-12, -9), (2, 1)), ((2, 1), (10, -6)), ((2, 1), (-3, 12)), ((-3, 12), (7, 15))):
            pygame.draw.line(ecran, (170, 60, 70), (self.s(cx + a[0]), self.s(cy + a[1])), (self.s(cx + b[0]), self.s(cy + b[1])),
                             max(1, self.s(1.4)))
        self.texte(ecran, str(vagues), "titre2", 13, (230, 150, 160), (cx + 15, cy + 15), "center")

    def cases_libres(self, ecran, libres):
        """Defense in hand: every free cell is outlined with a discreet rounded square."""
        for c, l in libres:
            self.rect_alpha(ecran, T["case.libre"], (c * CASE + 5, l * CASE + 5, 38, 38), 7, 1.5)

    def serveur(self, ecran, col, lig, vie, vie_max, flash=False):
        """The server rack, its 5 lights (green while it has life) and its flash when hit."""
        spr = self.image("sprites", "serveur")
        x, y = col * CASE, lig * CASE
        ecran.blit(spr, (self.s(x), self.s(y)))
        m = META["serveur"]
        verts = math.ceil(5 * vie / vie_max) if vie > 0 and vie_max > 0 else 0
        for i, (vx, vy) in enumerate(m["voyants"]):
            coul = T["voyant.vert"] if (4 - i) < verts else T["voyant.rouge"]
            r = self.s(m["voyant_halo"])
            halo = pygame.Surface((2 * r + 2, 2 * r + 2), pygame.SRCALPHA)
            pygame.draw.circle(halo, coul + (T["voyant.halo.alpha"],), (r + 1, r + 1), r)
            ecran.blit(halo, halo.get_rect(center=(self.s(x + vx), self.s(y + vy))))
            pygame.draw.circle(ecran, coul, (self.s(x + vx), self.s(y + vy)), self.s(m["voyant_rayon"]))
            pygame.draw.circle(ecran, (255, 255, 255), (self.s(x + vx - 2), self.s(y + vy - 2)), max(1, self.s(2)))
        if flash:
            masque = pygame.mask.from_surface(spr)
            ecran.blit(masque.to_surface(setcolor=T["serveur.flash"], unsetcolor=(0, 0, 0, 0)), (self.s(x), self.s(y)))
        self.texte(ecran, "SERVEUR", "titre2", TAILLES["plateau.etiquette"], T["etiquette"], (x + 48, y - 26),
                   "midtop", ombre=True)

    def defense(self, ecran, forme, couleur, col, lig, angle=0, fantome=False, voie=None, niveau=0, temps=0.0):
        """voie, niveau: the upgrade, drawn as a modified defense (provisional, until the design's overlays):
        path A (power) = an armour plate with rivets on the base; at level 2, four emitter fins and a bigger defense;
        path B (reach, speed) = a radar sweep turning on the base, with satellites; at level 2, a double sweep."""
        cx, cy = col * CASE + 24, lig * CASE + 24
        c = rgb(couleur)
        if not fantome:
            self.centre(ecran, self.image("sprites", "defense-socle"), cx, cy)
            if niveau and voie == "A":
                self._blindage(ecran, c, cx, cy, niveau)
        spr = self.teinte(f"defense-{forme}", couleur, 1.1 if niveau == 2 and voie == "A" else 1.0)
        if angle:
            spr = pygame.transform.rotozoom(spr, angle, 1)
        if fantome:
            spr = spr.copy()
            spr.set_alpha(T["fantome.alpha"])
        self.centre(ecran, spr, cx, cy)
        if niveau and voie == "B" and not fantome:
            self._radar(ecran, c, cx, cy, niveau, temps)
            self._satellites(ecran, c, cx, cy, niveau, temps)

    def _pts(self, pts):
        """List of points -> screen pixels."""
        return [(self.s(x), self.s(y)) for x, y in pts]

    def _blindage(self, ecran, c, cx, cy, niveau):
        """Upgrade path A: armour plate with rivets; at level 2, four emitter fins."""
        sombre = tuple(int(v * 0.32) for v in c)
        if niveau == 2:   # emitter fins on the four sides, under the plate
            for a in range(4):
                ux, uy = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
                vx, vy = -uy, ux
                fin = [(cx + ux * 20 + vx * 9, cy + uy * 20 + vy * 9), (cx + ux * 31 + vx * 4, cy + uy * 31 + vy * 4),
                       (cx + ux * 31 - vx * 4, cy + uy * 31 - vy * 4), (cx + ux * 20 - vx * 9, cy + uy * 20 - vy * 9)]
                pygame.draw.polygon(ecran, (6, 10, 22), self._pts(fin))
                inner = [(x + (cx - x) * 0.12, y + (cy - y) * 0.12) for x, y in fin]
                pygame.draw.polygon(ecran, c, self._pts(inner))
        octo = [(cx + 27 * math.cos(math.pi / 8 + k * math.pi / 4), cy + 27 * math.sin(math.pi / 8 + k * math.pi / 4))
                for k in range(8)]
        pygame.draw.polygon(ecran, (6, 10, 22), self._pts(octo))
        inner = [(x + (cx - x) * 0.1, y + (cy - y) * 0.1) for x, y in octo]
        pygame.draw.polygon(ecran, sombre, self._pts(inner))
        pygame.draw.polygon(ecran, c, self._pts(inner), max(1, self.s(2.6)))
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            x, y = cx + 21 * math.cos(a), cy + 21 * math.sin(a)
            pygame.draw.circle(ecran, (6, 10, 22), (self.s(x), self.s(y)), max(1, self.s(2.6)))
            pygame.draw.circle(ecran, (235, 240, 255), (self.s(x), self.s(y)), max(1, self.s(1.6)))

    def _radar(self, ecran, c, cx, cy, niveau, temps):
        """Upgrade path B: a radar sweep turning above the defense (two at level 2)."""
        r = 30
        taille = self.s(2 * r) + 4
        surf = pygame.Surface((taille, taille), pygame.SRCALPHA)
        o = taille / 2
        pygame.draw.circle(surf, c + (90,), (o, o), self.s(r), max(1, self.s(1.4)))
        for balayage in range(niveau):
            debut = math.radians(temps * 140) + balayage * math.pi
            for i in range(12):   # a fading wedge, brightest at its leading edge
                a0 = debut - math.radians(5.5) * (i + 1)
                a1 = debut - math.radians(5.5) * i
                alpha = int(85 * (1 - i / 12))
                pts = [(o, o)] + [(o + self.s(r) * math.cos(a0 + (a1 - a0) * t / 3), o + self.s(r) * math.sin(a0 + (a1 - a0) * t / 3))
                                  for t in range(4)]
                pygame.draw.polygon(surf, c + (alpha,), pts)
            pygame.draw.line(surf, (235, 240, 255, 170), (o + self.s(r * 0.68) * math.cos(debut), o + self.s(r * 0.68) * math.sin(debut)),
                             (o + self.s(r) * math.cos(debut), o + self.s(r) * math.sin(debut)), max(1, self.s(1.4)))
        ecran.blit(surf, surf.get_rect(center=(self.s(cx), self.s(cy))))

    def _satellites(self, ecran, c, cx, cy, niveau, temps):
        """Upgrade path B: satellites in orbit (2, then 3)."""
        n = 2 if niveau == 1 else 3
        for i in range(n):
            a = -math.radians(temps * 70) + i * 2 * math.pi / n
            x, y = cx + 30 * math.cos(a), cy + 30 * math.sin(a)
            pygame.draw.circle(ecran, (6, 10, 22), (self.s(x), self.s(y)), max(2, self.s(4.2)))
            pygame.draw.circle(ecran, c, (self.s(x), self.s(y)), max(1, self.s(3)))
            pygame.draw.circle(ecran, (245, 248, 255), (self.s(x - 0.8), self.s(y - 0.8)), max(1, self.s(1.1)))

    def paquet(self, ecran, forme, couleur, x, y, vie=1.0, grand=False, temps=0.0, ralenti=None, boss=0, portee_boss=0):
        """A packet: its animation, its slow-down halo, its life bar; the APT bigger with its red aura."""
        f = GEOMETRIE["paquet.grand"] / GEOMETRIE["paquet"] if grand else 1.0
        if boss:   # the APT: bigger, a red pulsing aura and the reach of its strikes
            f = 1.9
            r = portee_boss * CASE
            taille = self.s(2 * r) + 6
            aura = pygame.Surface((taille, taille), pygame.SRCALPHA)
            o = taille / 2
            pouls = 0.5 + 0.5 * math.sin(temps * 5)
            pygame.draw.circle(aura, (255, 60, 70, int(22 + 18 * pouls)), (o, o), self.s(r))
            pygame.draw.circle(aura, (255, 90, 100, int(110 + 80 * pouls)), (o, o), self.s(r), max(1, self.s(1.6)))
            pygame.draw.circle(aura, (255, 60, 70, int(70 + 60 * pouls)), (o, o), self.s(17 + 3 * pouls))
            ecran.blit(aura, aura.get_rect(center=(self.s(x), self.s(y))))
        if ralenti is not None:
            halo = self.teinte("effet-ralenti", ralenti, f)
            self.centre(ecran, pygame.transform.rotate(halo, (temps * 30) % 360), x, y)
        m = META[f"paquet-{forme}"]
        image = int(temps * 1000 / m["duree_ms"]) % m["images"] + 1
        self.centre(ecran, self.teinte(f"paquet-{forme}-f{image}", couleur, f), x, y)
        lw, lh = GEOMETRIE["paquet.vie"]
        lw *= f
        dy = GEOMETRIE["paquet.grand.vie.dy" if grand else "paquet.vie.dy"]
        if boss:
            lw, lh, dy = lw * 1.6, lh + 1, dy * 1.5
        bx, by = x - lw / 2, y + dy - lh / 2
        self.rect_alpha(ecran, T["paquet.vie.fond"], (bx - 1.5, by - 1.5, lw + 3, lh + 3), 3)
        coul = T["paquet.vie.pleine"] if vie > 0.35 else T["paquet.vie.basse"]
        pygame.draw.rect(ecran, coul, (self.s(bx), self.s(by), max(1, self.s(lw * max(0.0, vie))), max(1, self.s(lh))),
                         border_radius=self.s(2))

    def portee(self, ecran, couleur, col, lig, rayon_cases):
        """The range of a defense: a translucent circle of its colour."""
        r = max(2, self.s(rayon_cases * CASE))
        surf = pygame.Surface((2 * r + 4, 2 * r + 4), pygame.SRCALPHA)
        c = rgb(couleur)
        pygame.draw.circle(surf, c + (T["portee.fond.alpha"],), (r + 2, r + 2), r)
        pygame.draw.circle(surf, c + (T["portee.bord.alpha"],), (r + 2, r + 2), r, max(1, self.s(2)))
        ecran.blit(surf, surf.get_rect(center=(self.s(col * CASE + 24), self.s(lig * CASE + 24))))

    def case_survol(self, ecran, col, lig, valide=True):
        """The cell under the mouse, defense in hand: valid (green) or not (red cross)."""
        x, y = col * CASE + 2, lig * CASE + 2
        p = "case.valide" if valide else "case.interdite"
        self.rect_alpha(ecran, T[p], (x, y, 44, 44), 7)
        self.rect_alpha(ecran, T[p + ".bord"], (x, y, 44, 44), 7, 2.5)
        if not valide:
            for a, b in (((14, 14), (34, 34)), ((34, 14), (14, 34))):
                pygame.draw.line(ecran, T[p + ".bord"][:3], (self.s(x - 2 + a[0]), self.s(y - 2 + a[1])),
                                 (self.s(x - 2 + b[0]), self.s(y - 2 + b[1])), max(1, self.s(4)))

    def tir(self, ecran, couleur, de, vers):
        """A shot: a beam of the defense's colour with a halo."""
        c = rgb(couleur)
        a, b = (self.s(de[0]), self.s(de[1])), (self.s(vers[0]), self.s(vers[1]))
        x0, y0 = min(a[0], b[0]), min(a[1], b[1])
        m = max(2, self.s(T["tir.halo.largeur"]))
        surf = pygame.Surface((abs(a[0] - b[0]) + 2 * m, abs(a[1] - b[1]) + 2 * m), pygame.SRCALPHA)
        pygame.draw.line(surf, c + (T["tir.halo.alpha"],), (a[0] - x0 + m, a[1] - y0 + m), (b[0] - x0 + m, b[1] - y0 + m), m)
        ecran.blit(surf, (x0 - m, y0 - m))
        pygame.draw.line(ecran, c, a, b, max(1, self.s(T["tir.coeur.largeur"])))
        pygame.draw.line(ecran, T["tir.filet"], a, b, max(1, self.s(1.5)))

    def effet(self, ecran, nom, couleur, x, y, facteur=1.0):
        """A frame of an effect (impact, disappearance), tinted."""
        self.centre(ecran, self.teinte(nom, couleur, facteur), x, y)

    # -- upgrades (provisional drawing, until the design delivers the overlays) ------
    def selection(self, ecran, col, lig):
        """The defense whose upgrade panel is open."""
        cx, cy = col * CASE + 24, lig * CASE + 24
        self.rect_alpha(ecran, (255, 255, 255, 230), (cx - 27, cy - 27, 54, 54), 11, 2)

    # ------------------------------------------------------------ interface (world px)
    # characteristics shown in the upgrade panel: (key, label, unit), two columns
    CARACS = (("degats", "Dégâts", ""), ("cadence", "Cadence", " tir/s"), ("portee", "Portée", " px"),
              ("ralentissement", "Ralenti", " %"), ("cibles", "Cibles", ""))

    @staticmethod
    def _carac(key, value):
        """A characteristic as shown: the slowdown in %, the others as they are (no useless decimals)."""
        value = value or 0
        return f"{value * 100:g}" if key == "ralentissement" else f"{value:g}"

    def panneau_amelioration(self, ecran, cx, cy, nom, couleur, niveau, voie, offres, credits, vente, survol=None,
                             carac=None, apres=None):
        """Upgrade panel next to the defense centred on (cx, cy), world px.
        offres: [(letter, upgrade or None, price, state, effect text)]. carac: the defense's settings now (dégâts,
        portée…); apres: the same after the hovered upgrade, shown as « 10 » 30 ». Returns {key: Rect} in world px."""
        lignes = (len(self.CARACS) + 1) // 2 if carac else 0
        w, h = 470 if carac else 430, 356 + (lignes * 30 + 14 if lignes else 0)
        c = rgb(couleur)
        x = cx + 50 if cx + 50 + w <= MONDE_L - 12 else cx - 50 - w
        y = min(max(12, cy - h / 2), BARRE_Y - h - 12)
        self.neuf(ecran, "cadre-code", x, y, w, h)
        rects = {"cadre": pygame.Rect(x, y, w, h)}
        self.texte(ecran, nom, "titre", 26, T["texte"], (x + 22, y + 16))
        sous = f"Niveau {niveau} · voie {voie}" if niveau else "Clique sur une amélioration (ou touche A, B)"
        self.texte(ecran, sous, "texte", 19, T["texte.doux"], (x + 22, y + 52))
        by = y + 88
        if carac:
            for i, (cle, lib, unite) in enumerate(self.CARACS):
                px, py = x + 22 + (i % 2) * 200, by + (i // 2) * 30
                avant = self._carac(cle, carac.get(cle))
                change = apres is not None and self._carac(cle, apres.get(cle)) != avant
                self.texte(ecran, lib, "texte", 18, T["texte.doux"], (px, py))
                r = self.texte(ecran, avant + ("" if change else unite), "texte.gras", 19, T["texte"], (px + 84, py))
                if change:   # the unit once, after the new value: « 1.5 » 4.5 tir/s »
                    self.texte(ecran, "» " + self._carac(cle, apres.get(cle)) + unite, "texte.gras", 19, c, (r.right + 8, py))
            by += lignes * 30 + 14
        for lettre, up, prix, etat, effet in offres:
            actif = etat == "ok" and prix <= credits
            self.neuf(ecran, "bouton-survol" if actif and survol == lettre else "bouton", x + 14, by, w - 28, 90)
            self.neuf(ecran, "touche", x + 28, by + 14, 30, 30)
            self.texte(ecran, lettre, "titre2", TAILLES["bouton.touche"], T["bouton.touche.texte"], (x + 43, by + 28), "center")
            if up is None:
                self.texte(ecran, "Pas d'amélioration", "texte", 20, T["texte.faible"], (x + 72, by + 16))
            else:
                self.texte(ecran, up["nom"], "texte.gras", 21, T["texte"], (x + 72, by + 14))
                self.texte(ecran, effet, "texte", 19, c, (x + 72, by + 50))
                if etat == "ok":
                    self.texte(ecran, str(prix), "titre2", TAILLES["bouton.prix"],
                               T["prix.manque"] if prix > credits else T["prix.ok"], (x + w - 32, by + 14), "topright")
                elif etat == "max":
                    self.texte(ecran, "MAX", "titre2", 22, T["texte.doux"], (x + w - 32, by + 16), "topright")
                else:
                    self.rect_alpha(ecran, (5, 10, 22, 175), (x + 14, by, w - 28, 90), 12)
                    self.texte(ecran, "fermée", "texte", 19, T["texte.faible"], (x + w - 32, by + 16), "topright")
            rects[lettre] = pygame.Rect(x + 14, by, w - 28, 90)
            by += 98
        self.neuf(ecran, "bouton-survol" if survol == "V" else "bouton", x + 14, by + 4, w - 28, 54)
        self.neuf(ecran, "touche", x + 28, by + 16, 30, 30)
        self.texte(ecran, "V", "titre2", TAILLES["bouton.touche"], T["bouton.touche.texte"], (x + 43, by + 30), "center")
        self.texte(ecran, f"Vendre : +{vente} crédits", "texte.gras", 21, T["texte"], (x + 72, by + 31), "midleft")
        rects["V"] = pygame.Rect(x + 14, by + 4, w - 28, 54)
        return rects

    def bandeaux(self, ecran, messages):
        """messages: list of (text, kind, alpha), kind 'alerte' | 'danger' | 'info'; 3 at most."""
        styles = {"alerte": ("alerte", "alerte", T["alerte.texte"]),
                  "danger": ("alerte-danger", "alerte", T["alerte.danger.texte"]),
                  "info": ("alerte-info", "info", T["alerte.info.texte"])}
        y = 12
        for i, (txt, genre, alpha) in enumerate(messages[:3]):
            f = 1.0 if i == 0 else 0.72          # the first banner (the wave) full size, the others smaller
            h, taille, ico = 58 * f, TAILLES["alerte"] * f, 36 * f
            w = min(MONDE_L - 60, self.largeur(txt, "titre", taille) + (20 + 14 + 26) * f + ico)
            x = (MONDE_L - w) / 2
            couche = pygame.Surface(ecran.get_size(), pygame.SRCALPHA)
            if genre in MENACES:
                fond, bord, coul = MENACES[genre]
                self.rect_alpha(couche, fond, (x, y, w, h), 14 * f)
                self.rect_alpha(couche, tuple(bord) + (255,), (x, y, w, h), 14 * f, 3 * f)
                ic = "alerte"
            else:
                cadre, ic, coul = styles.get(genre, styles["alerte"])
                self.neuf(couche, cadre, x, y, w, h)
            icone = self.image("sprites", ic, (self.s(ico), self.s(ico)))
            couche.blit(icone, (self.s(x + 20 * f), self.s(y + (h - ico) / 2)))
            self.texte(couche, txt, "titre", taille, coul, (x + 20 * f + ico + 14 * f, y + h / 2), "midleft")
            if alpha < 255:
                couche.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
            ecran.blit(couche, (0, 0))
            y += h + 6

    def record(self, ecran, texte):
        """The record of this kind of game, discreet, in the top right corner of the board."""
        self.texte(ecran, texte, "titre2", 19, T["texte.doux"], (MONDE_L - 24, 16), "topright", ombre=True)

    def barre(self, ecran, vie, vie_max, credits, vague, defenses, choisie=None, survol=None, aide1="", aide2="",
              libelle_vague="VAGUE"):
        """defenses: list of dict(nom, forme, couleur, prix); compact (key, icon, price) from 5 on.
        Returns the rectangles of the buttons, world px."""
        y0 = BARRE_Y
        self.neuf(ecran, "barre-bas", 0, y0, MONDE_L, 120)
        frac = max(0.0, min(1.0, vie / vie_max)) if vie_max else 0.0
        cv = T["vie.ok"] if frac > .5 else T["vie.alerte"] if frac > .25 else T["vie.critique"]

        def stat(x, ic, lib, val, coul, suite=None):
            ecran.blit(self.image("sprites", ic), (self.s(x), self.s(y0 + 30)))
            self.texte(ecran, lib, "titre2", TAILLES["barre.libelle"], T["texte.doux"], (x + 50, y0 + 22))
            taille = TAILLES["barre.chiffre"] if len(val) <= 4 else 34   # "20/20" must not touch the separator
            r = self.texte(ecran, val, "titre", taille, coul, (x + 50, y0 + 38 + (TAILLES["barre.chiffre"] - taille) / 2))
            if suite:
                self.texte(ecran, suite, "titre2", TAILLES["barre.chiffre.suite"], T["texte.faible"], (r.right + 2, y0 + 55))
        stat(28, "hud-vie", "SERVEUR", _nombre(vie), cv, f"/{_nombre(vie_max)}")
        pygame.draw.rect(ecran, T["vie.jauge.fond"], (self.s(30), self.s(y0 + 98), self.s(170), self.s(7)),
                         border_radius=self.s(3.5))
        if frac > 0:
            pygame.draw.rect(ecran, cv, (self.s(30), self.s(y0 + 98), max(1, self.s(170 * frac)), self.s(7)),
                             border_radius=self.s(3.5))
        stat(240, "hud-credits", "CRÉDITS", _nombre(credits), T["credits"])
        stat(420, "hud-vague", libelle_vague, str(vague), T["vague"])
        pygame.draw.rect(ecran, T["barre.separateur"], (self.s(586), self.s(y0 + 20), max(1, self.s(2)), self.s(80)))
        compact = len(defenses) >= 5
        bw, gap = (108, 12) if compact else (230, 14)
        x = 612
        rects = []
        for i, d in enumerate(defenses):
            by, bh = y0 + 12, 98
            self.neuf(ecran, "bouton-survol" if i in (choisie, survol) else "bouton", x, by, bw, bh)
            manque = d["prix"] > credits
            cp = T["prix.manque"] if manque else T["prix.ok"]
            ico = self.teinte(f"defense-{d['forme']}-icone", d["couleur"])
            if manque:
                ico = ico.copy()
                ico.set_alpha(T["icone.manque.alpha"])
            if compact:
                self.neuf(ecran, "touche", x + 8, by + 8, 28, 28)
                self.texte(ecran, str(i + 1), "titre2", TAILLES["bouton.touche"], T["bouton.touche.texte"],
                           (x + 22, by + 21), "center")
                self.centre(ecran, ico, x + 66, by + 36)
                self.texte(ecran, _nombre(d["prix"]), "titre2", TAILLES["bouton.prix"], cp, (x + bw / 2, by + 74), "center")
            else:
                self.centre(ecran, ico, x + 34, by + 49)
                self.neuf(ecran, "touche", x + 64, by + 14, 30, 30)
                self.texte(ecran, str(i + 1), "titre2", TAILLES["bouton.touche"], T["bouton.touche.texte"],
                           (x + 79, by + 28), "center")
                nom = d["nom"]
                while len(nom) > 3 and self.largeur(nom, "texte.gras", TAILLES["bouton.nom"]) > bw - 114:
                    nom = nom[:-2] + "…"
                self.texte(ecran, nom, "texte.gras", TAILLES["bouton.nom"], T["texte"], (x + 104, by + 15))
                self.texte(ecran, _nombre(d["prix"]), "titre2", TAILLES["bouton.prix"], cp, (x + 64, by + 54))
            if i == choisie:
                pygame.draw.rect(ecran, rgb(d["couleur"]), (self.s(x + 10), self.s(by + bh - 10), self.s(bw - 20),
                                 max(1, self.s(T["bouton.choisi.trait"]))), border_radius=self.s(2.5))
            rects.append(pygame.Rect(x, by, bw, bh))
            x += bw + gap
        self.texte(ecran, aide1, "texte.gras", TAILLES["barre.aide"], T["texte"], (MONDE_L - 30, y0 + 44), "midright")
        self.texte(ecran, aide2, "texte", TAILLES["barre.aide2"], T["texte.doux"], (MONDE_L - 30, y0 + 82), "midright")
        return rects

    # ------------------------------------------------------------ screens
    def voile(self, ecran):
        """Darkens the game under an end screen."""
        v = pygame.Surface(ecran.get_size(), pygame.SRCALPHA)
        v.fill(T["ecran.voile"])
        ecran.blit(v, (0, 0))

    def ecran_fin(self, ecran, gagnee, survie=False, vagues=0, record=False, meilleur="", total=10):
        """End of the game; meilleur: the record in words (shown unless this game is the new record)."""
        self.voile(ecran)
        w = 840
        h = 500
        x, y = (MONDE_L - w) / 2, (BARRE_Y - h) / 2 + 20
        self.neuf(ecran, "cadre-fin-gagnee" if gagnee else "cadre-fin-perdue", x, y, w, h)
        self.centre(ecran, self.image("sprites", "fin-gagnee" if gagnee else "fin-perdue"), MONDE_L / 2, y + 112)
        self.texte(ecran, "Serveur protégé !" if gagnee else "Serveur compromis…", "titre", TAILLES["ecran.titre"],
                   T["fin.gagnee" if gagnee else "fin.perdue"], (MONDE_L / 2, y + 236), "center", ombre=True)
        yy = y + 310
        if survie:
            self.texte(ecran, f"Vagues tenues : {vagues}", "titre2", TAILLES["ecran.sous_titre"], T["texte"],
                       (MONDE_L / 2, yy), "center")
        else:
            self.texte(ecran, (f"Vagues repoussées : {vagues}/{total}" if gagnee else f"Vagues tenues : {vagues}/{total}"),
                       "titre2", TAILLES["ecran.sous_titre"], T["texte"], (MONDE_L / 2, yy), "center")
        yy += 60
        txt = "Nouveau record !" if record else f"Record : {meilleur}"
        bw = self.largeur(txt, "titre", 30) + 48
        self.rect_alpha(ecran, T["fin.record"] + (36,), (MONDE_L / 2 - bw / 2, yy - 26, bw, 52), 26)
        self.rect_alpha(ecran, T["fin.record"] + (220,), (MONDE_L / 2 - bw / 2, yy - 26, bw, 52), 26, 3)
        self.texte(ecran, txt, "titre", 30, T["fin.record"], (MONDE_L / 2, yy), "center")
        yy += 66
        self.texte(ecran, "R : rejouer", "texte.gras", TAILLES["ecran.texte"], T["texte.doux"], (MONDE_L / 2, yy + 8), "center")

    def ecran_erreur(self, ecran, ligne, code, colonne, longueur, message, conseil, original, fichier="regles.py"):
        """code: list of (number, text); the faulty line is underlined from colonne, longueur characters."""
        ecran.fill(T["erreur.fond"])
        rng = random.Random(3)
        n = 48
        for c in range(MONDE_L // n + 1):
            for l in range(MONDE_H // n + 1):
                surf = self.image("tuiles", f"tuile-fond-{rng.choice((1, 1, 1, 2, 3, 4, 5, 6))}",
                                  (self.s((c + 1) * n) - self.s(c * n), self.s((l + 1) * n) - self.s(l * n))).copy()
                surf.set_alpha(120)
                ecran.blit(surf, (self.s(c * n), self.s(l * n)))
        w, h = 1410, 800
        x, y = (MONDE_L - w) / 2, (MONDE_H - h) / 2
        self.neuf(ecran, "cadre-erreur", x, y, w, h)
        ecran.blit(self.image("sprites", "erreur-icone"), (self.s(x + 56), self.s(y + 46)))
        self.texte(ecran, "Le jeu s'est arrêté : il y a une erreur dans ton code.", "texte", TAILLES["erreur.intro"],
                   T["texte.doux"], (x + 210, y + 64))
        r = self.texte(ecran, "Erreur dans ", "titre", TAILLES["erreur.titre"], T["erreur.titre"], (x + 210, y + 102))
        r = self.texte(ecran, fichier, "titre", TAILLES["erreur.titre"], T["erreur.fichier"], (r.right, y + 102))
        if ligne:
            self.texte(ecran, f", ligne {ligne}", "titre", TAILLES["erreur.titre"], T["erreur.titre"], (r.right, y + 102))
        cx, cy, cw = x + 60, y + 210, w - 120
        lh = 44
        my = cy
        if code:
            ch = lh * len(code) + 36
            self.neuf(ecran, "cadre-code", cx, cy, cw, ch)
            f = self.police("code", TAILLES["erreur.code"])
            cl = f.size("M")[0] / self.k
            maxi = int((cw - 130) / cl)
            for i, (num, txt) in enumerate(code):
                if len(txt) > maxi:
                    txt = txt[:maxi - 1] + "…"
                ly = cy + 18 + i * lh
                fautive = num == ligne
                if fautive:
                    pygame.draw.rect(ecran, T["erreur.ligne.fond"], (self.s(cx + 3), self.s(ly), self.s(cw - 6), self.s(lh)))
                    pygame.draw.rect(ecran, T["erreur.ligne.marque"], (self.s(cx + 3), self.s(ly), max(1, self.s(6)),
                                                                       self.s(lh)))
                self.texte(ecran, f"{num:>3}", "code", TAILLES["erreur.code"],
                           T["erreur.ligne.marque"] if fautive else T["erreur.code.numero"], (cx + 26, ly + lh / 2), "midleft")
                self.texte(ecran, txt, "code", TAILLES["erreur.code"], T["texte"] if fautive else T["erreur.code.texte"],
                           (cx + 104, ly + lh / 2), "midleft")
                if fautive and longueur:
                    ux = cx + 104 + colonne * cl
                    longueur = min(longueur, maxi - colonne)
                    pts = [(ux + j * 4.5, ly + lh - 7 + (3 if j % 2 else -1)) for j in range(int(longueur * cl / 4.5) + 1)]
                    if len(pts) > 1:
                        pygame.draw.lines(ecran, T["erreur.ligne.marque"], False, [(self.s(a), self.s(b)) for a, b in pts],
                                          max(1, self.s(3)))
            my = cy + ch + 38
        self.texte(ecran, message[:110], "texte.gras", TAILLES["erreur.message"], T["erreur.message"], (cx, my))
        if original:
            self.texte(ecran, ("Message de Python : " + original)[:120], "code", 21, T["texte.faible"], (cx, my + 48))
        if conseil:
            ky = my + 108
            self.neuf(ecran, "cadre-conseil", cx, ky, cw, 108)
            ecran.blit(self.image("sprites", "conseil"), (self.s(cx + 28), self.s(ky + 36)))
            self.texte(ecran, "CONSEIL", "titre2", 19, T["erreur.conseil.titre"], (cx + 86, ky + 20))
            self.texte(ecran, conseil[:110], "texte", TAILLES["erreur.texte"], T["erreur.conseil.texte"], (cx + 86, ky + 50))
        self.texte(ecran, "Corrige, enregistre, puis relance le jeu.", "titre", TAILLES["erreur.consigne"], T["texte"],
                   (MONDE_L / 2, y + h - 62), "center")


def axe_cable(trace):
    """The cable's centre line (design units), following the tiles: straight through the cells, quarter circles of
    radius 24 in the bends. Returns (points, cumulative lengths)."""
    milieu = {"haut": (24, 0), "bas": (24, 48), "gauche": (0, 24), "droite": (48, 24)}

    def cote(ici, la):
        return {(1, 0): "droite", (-1, 0): "gauche", (0, 1): "bas", (0, -1): "haut"}[(la[0] - ici[0], la[1] - ici[1])]
    pts = []
    for i, (c, l) in enumerate(trace):
        ox, oy = c * CASE, l * CASE
        entree = (34, 24) if i == 0 else milieu[cote((c, l), trace[i - 1])]
        sortie = (34, 24) if i == len(trace) - 1 else milieu[cote((c, l), trace[i + 1])]
        if entree[0] != sortie[0] and entree[1] != sortie[1] and 0 < i < len(trace) - 1:   # bend
            cx = 48 if 48 in (entree[0], sortie[0]) else 0
            cy = 48 if 48 in (entree[1], sortie[1]) else 0
            a1 = math.atan2(entree[1] - cy, entree[0] - cx)
            a2 = math.atan2(sortie[1] - cy, sortie[0] - cx)
            da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
            morceau = [(cx + 24 * math.cos(a1 + da * t / 8), cy + 24 * math.sin(a1 + da * t / 8)) for t in range(9)]
        else:
            morceau = [entree, sortie]
        for x, y in morceau:
            p = (ox + x, oy + y)
            if not pts or abs(pts[-1][0] - p[0]) + abs(pts[-1][1] - p[1]) > 1e-6:
                pts.append(p)
    cumul = [0.0]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        cumul.append(cumul[-1] + math.hypot(x2 - x1, y2 - y1))
    return pts, cumul


def _point(pts, cumul, d):
    """Point of the cable's axis at a distance along it."""
    import bisect
    i = min(max(1, bisect.bisect_left(cumul, d)), len(pts) - 1)
    (x1, y1), (x2, y2) = pts[i - 1], pts[i]
    seg = cumul[i] - cumul[i - 1] or 1
    t = (d - cumul[i - 1]) / seg
    return x1 + (x2 - x1) * t, y1 + (y2 - y1) * t


def _morceau(pts, cumul, a, b):
    """The part of the polyline between the distances a and b."""
    import bisect
    i, j = bisect.bisect_right(cumul, a), bisect.bisect_left(cumul, b)
    return [_point(pts, cumul, a)] + pts[i:j] + [_point(pts, cumul, b)]


def tuile_cable(trace, i):
    """(tile name, reversed) for cell i of the cable."""
    if i == 0:
        return "entree-internet", False
    if i == len(trace) - 1:
        return "raccord-serveur", False
    ici = trace[i]

    def cote(a):
        return {(1, 0): "droite", (-1, 0): "gauche", (0, 1): "bas", (0, -1): "haut"}[(a[0] - ici[0], a[1] - ici[1])]
    a, b = cote(trace[i - 1]), cote(trace[i + 1])     # a = where the flow comes from
    s = {a, b}
    if s == {"gauche", "droite"}:
        return "horizontal", a == "droite"
    if s == {"haut", "bas"}:
        return "vertical", a == "bas"
    v = "haut" if "haut" in s else "bas"
    h = "droite" if "droite" in s else "gauche"
    return f"coude-{v}-{h}", a != v
