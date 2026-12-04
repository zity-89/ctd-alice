# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Florent « fls » Sautour et Sébastien « sebthar » Tharaud
#
# CTD (Cyber Tower Defense) : moteur du jeu des ateliers ap08 et ap09.
# Ce fichier fait tourner le jeu : tu n'as pas besoin de le lire ni de le modifier.
# Tout ce que tu changes se trouve dans regles.py.
#
# For the teachers (in English, like all the code): how the engine is organised, top to bottom.
#   - settings: the board, the elements, the upgrades, the difficulty (DIFFICULTY, LEVELS, BOSS);
#   - the functions called from regles.py (creer_paquet, creer_defense, creer_amelioration, envoyer, pause,
#     afficher) record what the student asks in _S (one object for all that state); Game reads and checks it,
#     and explains every mistake in French;
#   - geometry of the cable, records (signed file in the home folder);
#   - Game holds a game: waves (planned by vague(), then hardened: more packets, faster, tougher, the APT),
#     packets moving along the cable, defenses shooting, upgrades, sales, records;
#   - Game.draw() hands everything to ctd/rendu.py (the design); Screen is the window; Controls the keyboard
#     and the mouse; lancer() is the loop.
#   The balance was set with sources/sio1/ap08/outils/simulateur.py (not given to students).

import bisect
import contextlib
import hashlib
import json
import math
import os
import random
import traceback

import pygame

from ctd.palette import COULEURS

# --- Board (world coordinates: the screen shows them at its own resolution) ---------
CELL = 64
COLS, ROWS = 30, 15
HUD_H = 120
DESIGN_CELL = 48  # the design is drawn for 48 px cells: the board is drawn at the scale k x CELL / DESIGN_CELL
B = DESIGN_CELL / CELL  # world px -> board units of the renderer
WIDTH, HEIGHT = COLS * CELL, ROWS * CELL + HUD_H
FPS = 60

# The cable: its corners (grid cells), from the Internet (column 0) to the server (columns 28-29, 4 rows;
# the cable plugs into its 3rd cell).
# The whole cable is one row lower than the top, to leave room for the banners.
CORNERS = [(0, 3), (5, 3), (5, 8), (2, 8), (2, 13), (9, 13), (9, 5), (13, 5), (13, 11), (17, 11), (17, 3),
           (22, 3), (22, 13), (26, 13), (26, 9), (27, 9)]
SERVER_COL = COLS - 2

# --- Elements ------------------------------------------------------------------------
BASE_PACKETS = ("spam", "ver", "virus", "rancongiciel")
BASE_DEFENSES = ("firewall", "antivirus", "honeypot")
PACKET_NAMES = {"spam": "Spam", "ver": "Ver", "virus": "Virus", "rancongiciel": "Rançongiciel", "apt": "APT"}
DEFENSE_NAMES = {"firewall": "Firewall", "antivirus": "Antivirus", "honeypot": "Honeypot"}
# Shapes: each element is drawn with one of these shapes, tinted with its colour.
PACKET_FORMS = ("enveloppe", "ver", "virus", "cadenas", "bombe")
DEFENSE_FORMS = ("bouclier", "viseur", "pot", "sablier", "antenne", "tourelle")   # pot: the honeypot's honey jar
FORM_ALIASES = {"loupe": "viseur"}  # the antivirus' shape was a magnifier before the design v2
BASE_FORMS = {"spam": "enveloppe", "ver": "ver", "virus": "virus", "rancongiciel": "cadenas",
              "firewall": "bouclier", "antivirus": "viseur", "honeypot": "pot"}
PACKET_SETTINGS = ("vie", "vitesse", "attaque", "recompense")
DEFENSE_SETTINGS = ("prix", "degats", "portee", "cadence", "ralentissement")
MAX_SLOW = 0.9  # a slow-down never stops a packet
MAX_CUSTOM_PACKETS = 6
MAX_CUSTOM_DEFENSES = 3
BIG_PACKET_HP = 300  # packets with this much life (or more) are drawn bigger
SLOW_TIME = 1.5  # seconds a packet stays slowed down
MAX_PACKETS = 300  # packets on the board at once: beyond, envoyer() is ignored and the wave's packets wait
MAX_PLAN = 1000  # packets in one wave: beyond, a while loop probably never stops
MAX_MESSAGES = 3  # banners on screen at once
MESSAGE_TIME = 3.0  # seconds a message stays on screen between waves (during a wave, it stays until the wave ends)
MESSAGE_FADE = 1.5  # seconds the messages of a wave take to fade out once it is over
AUTO_DELAY = 5.0  # seconds between two waves (they start on their own, except the first one), survival included
FLASH_TIME = 0.12  # seconds the server flashes when hit (or when the APT destroys a defense)
BEAM_TIME = 0.08  # seconds a shot stays on screen
LIVE_GAP = 14  # world px between the packets sent at once by an event
# The banner of each wave: its colour tells the worst packet of the wave, by its attack.
THREATS = ((1, "menace-jaune"), (2, "menace-orange"), (5, "menace-rouge"), (float("inf"), "menace-noir"))
STUDENT_FUNCTIONS = ("quand_paquet_touche", "quand_paquet_bloque", "quand_vague_commence", "quand_vague_finie",
                     "vague")
# Records: one per number of waves ("20") and one for survival ("0"). They are kept in the player's home folder,
# not in the game folder, and signed: a record edited by hand is ignored (it does not stop a determined
# player, but nobody beats the record of a neighbour with a text editor).
RECORD_FILE = os.path.join(os.path.expanduser("~"), ".ctd-records.json")
RECORD_KEY = "ctd-ap10-nimbus-soc"

PALETTE = COULEURS  # the 10 colours of the game, defined by the design (ctd/palette.py)
MESSAGE_KINDS = ("alerte", "danger", "info")
EFFECTS = {"effet-impact": (3, 0.06), "effet-disparition": (4, 0.07)}  # frames, seconds per frame

# Upgrades: two paths (A, B) per defense, two levels each. Level 2 costs LEVEL2_PRICE times the price
# and adds the same bonus again. The base defenses' upgrades are set here; the student writes the
# upgrades of the defenses he creates with creer_amelioration().
PATHS = ("A", "B")
MAX_LEVEL = 2
LEVEL2_PRICE = 2
SELL_RATE = 0.75  # selling gives back 75 % of what the defense cost (base price + upgrades)
UPGRADE_BONUSES = ("degats", "portee", "cadence", "ralentissement", "cibles")
UPGRADE_LABELS = (("degats", "Dégâts", ""), ("portee", "Portée", " px"), ("cadence", "Cadence", " tir/s"),
                  ("ralentissement", "Ralentissement", " %"), ("cibles", "Cibles", ""))
BASE_UPGRADES = {
    "firewall": {"A": dict(nom="Firewall blindé", prix=70, degats=20),
                 "B": dict(nom="Firewall rapide", prix=80, cadence=3)},
    "antivirus": {"A": dict(nom="Analyse profonde", prix=105, degats=90),
                  "B": dict(nom="Multi-scan", prix=120, cibles=2)},
    "honeypot": {"A": dict(nom="Honeypot étendu", prix=60, portee=50),
                 "B": dict(nom="Honeypot collant", prix=70, ralentissement=0.15)},
}

# --- Difficulty: set by the engine, the student's regles.py keeps its values ----------------
# The waves of vague() get harder with the wave NUMBER (more packets, faster, tougher: the "floor"), the first
# waves excepted. On top of that, the "director" adapts their toughness to the player: after each wave, it looks
# how far the packets got and makes the next wave tougher or softer to keep it tight, taking into account the
# defenses built since and the size of the new wave. A game of 10 waves is then as tight as a game of 30.
DIFFICULTY = {
    "opening": 3,        # the first waves are left as vague() plans them (2 in a game of 10 waves or less)
    "copies": 3.0,       # more packets: each packet of vague() comes x(1 + copies * (w / 18)^1.6) times,
                         # w = waves after the opening
    "speed": 0.5,        # faster packets: speed x(1 + speed * min(1, w / 25))
    "floor": 0.02,       # tougher packets, whatever the defenses: life x(1 + floor * w) at least
    "target": 0.75,      # director: 9 packets out of 10 stopped before this share of the cable
    "react": 0.5,        # how strongly the director corrects (0: not at all, 1: fully)
    "ruin": 2,           # waves before the cell of a destroyed defense can be built again
    "survival": 1.0,     # survival: share of survie_renfort applied (the game must last 10 to 15 waves),
    "survival_delay": 2, # ... from this many waves after the opening
}
# The level of difficulty, chosen in regles.py (difficulte = "normal"): each level changes the settings above.
# "tres difficile" is the balance set first with the simulator; the others are softer.
LEVELS = {
    "facile": dict(target=0.5, copies=1.2, speed=0.2, boss=0.5, survival_delay=6),
    "normal": dict(target=0.6, copies=1.8, speed=0.3, boss=0.7, survival_delay=4),
    "difficile": dict(target=0.68, copies=2.4, speed=0.4, boss=0.85, survival_delay=3),
    "tres difficile": dict(boss=1.0),
}
LEVEL_NAMES = {"facile": "FACILE", "normal": "NORMAL", "difficile": "DIFFICILE", "tres difficile": "TRÈS DIFFICILE"}

# The APT (advanced persistent threat): a boss, 4 times per game (at 25, 50, 75 and 100 % of the game;
# every 5 waves in survival), tougher each time, that destroys the defenses it passes by.
BOSS = {"life": 0.15, "growth": 0.35, "speed": 0.55, "attack": 3, "reach": 1.6, "every": (10.0, 9.0, 8.0, 7.0),
        "kills": 1,          # defenses destroyed at most by an APT: kills + its level (2 to 5)
        "form": "bombe", "colour": "gris", "survival_every": 5}

# The keys that choose a defense (1 to 6), on a QWERTY row and on an AZERTY row without Shift.
DEFENSE_KEYS = ("123456", "&é\"'(-")
SPEEDS = {1: 2, 2: 4, 4: 1}  # F: the next game speed


def _level(value):
    """"Très difficile", "tres_difficile"... -> "tres difficile"; None if it is not a level."""
    if not isinstance(value, str):
        return None
    key = value.strip().lower().replace("è", "e").replace("_", " ")
    return key if key in LEVELS else None


def _is_number(value):
    """True for an int or a float (not a bool, which Python also counts as a number)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _decimal(text):
    """French decimal comma: "x1.5" -> "x1,5"."""
    return text.replace(".", ",")


class RulesError(Exception):
    """An error caused by regles.py, explained in French for the student."""

    def __init__(self, message, line=None, code=""):
        super().__init__(message)
        self.line, self.code = line, code


# --- What the student's code fills in ----------------------------------------------
class _StudentState:
    """Everything the functions of regles.py write to, in one place.
    mode tells where the student's code is running:
      "plan" : vague() or quand_vague_commence() -> packets and messages go into the wave plan
      "live" : quand_paquet_touche() or quand_paquet_bloque() -> packets appear right away
      "off"  : anywhere else (quand_vague_finie, top of the file)"""

    def __init__(self):
        self.mode = "off"
        self.plan = []        # [(time, "packet" | "message", value)] of the wave being planned
        self.clock = 0.0      # time of the next packet of the plan
        self.spacing = 0.8    # seconds between two packets (delai_entre_paquets)
        self.live = []        # packets sent by an event, waiting to appear
        self.messages = []    # [text, seconds left (None: until the end of the wave), kind]
        self.in_wave = False
        self.created = {"paquet": {}, "defense": {}, "amelioration": {}}  # identifier -> arguments given

    def new_plan(self, spacing=None):
        """Empties the wave plan before vague() fills it."""
        self.plan.clear()
        self.clock = 0.0
        if spacing is not None:
            self.spacing = spacing


_S = _StudentState()


@contextlib.contextmanager
def _running(mode):
    """Runs the student's code in this mode ("plan" or "live"), back to "off" afterwards, even on an error."""
    _S.mode = mode
    try:
        yield
    finally:
        _S.mode = "off"


def _known_packets():
    """Identifiers that envoyer() accepts: the base packets and the ones created in regles.py."""
    return list(BASE_PACKETS) + list(_S.created["paquet"])


def _caller():
    """Line of regles.py that called us (to show it on the error screen)."""
    for frame in reversed(traceback.extract_stack()):
        if frame.filename.endswith("regles.py"):
            return frame.lineno, (frame.line or "").strip()
    return None, ""


def _record_creation(group, key, **args):
    """Keeps what creer_paquet/creer_defense/creer_amelioration received, with the line that called it."""
    line, code = _caller()
    _S.created[group][key] = dict(args, line=line, code=code)


# --- Functions the student calls from regles.py --------------------------------
def creer_paquet(identifiant, nom=None, vie=None, vitesse=None, attaque=None, recompense=None,
                 couleur=None, forme="enveloppe", **autres):
    """Crée un nouveau paquet malveillant, à envoyer ensuite avec envoyer("identifiant")."""
    _record_creation("paquet", identifiant, nom=nom, vie=vie, vitesse=vitesse, attaque=attaque,
                     recompense=recompense, couleur=couleur, forme=forme, autres=autres)


def creer_defense(identifiant, nom=None, prix=None, degats=None, portee=None, cadence=None,
                  ralentissement=0, couleur=None, forme="tourelle", **autres):
    """Crée une nouvelle défense, qui apparaît en bas de l'écran sur la touche suivante."""
    _record_creation("defense", identifiant, nom=nom, prix=prix, degats=degats, portee=portee, cadence=cadence,
                     ralentissement=ralentissement, couleur=couleur, forme=forme, autres=autres)


def creer_amelioration(defense, voie, nom=None, prix=None, degats=0, portee=0, cadence=0, ralentissement=0,
                       cibles=0, **autres):
    """Crée une amélioration (voie "A" ou "B") pour une défense que tu as créée.
    Les nombres sont des bonus, ajoutés aux réglages de la défense à chaque niveau."""
    _record_creation("amelioration", (defense, voie), nom=nom, prix=prix, degats=degats, portee=portee,
                     cadence=cadence, ralentissement=ralentissement, cibles=cibles, autres=autres)


def envoyer(paquet):
    """Envoie un paquet de ce type (spam, ver, virus, rancongiciel, ou un paquet que tu as créé)."""
    if paquet not in _known_packets():
        raise RulesError(f"envoyer(\"{paquet}\") : ce paquet n'existe pas. "
                         f"Choix possibles : {', '.join(_known_packets())}.")
    if _S.mode == "plan":
        if len(_S.plan) >= MAX_PLAN:
            raise RulesError(f"Plus de {MAX_PLAN} paquets dans une seule vague : "
                             "une boucle while qui ne s'arrête jamais ?")
        _S.plan.append((_S.clock, "packet", paquet))
        _S.clock += _S.spacing
    elif _S.mode == "live":
        _S.live.append(paquet)
    else:
        raise RulesError("envoyer(...) marche dans vague(), quand_vague_commence(), "
                         "quand_paquet_touche() et quand_paquet_bloque(), pas ici.")


def pause(secondes):
    """Attend quelques secondes avant le paquet suivant."""
    if not _is_number(secondes) or secondes < 0:
        raise RulesError("pause(...) attend un nombre de secondes positif, par exemple pause(2).")
    if _S.mode != "plan":
        raise RulesError("pause(...) marche seulement dans vague() et quand_vague_commence().")
    _S.clock += secondes


def afficher(texte, genre="alerte"):
    """Affiche un message en haut de l'écran (pendant une vague, il reste jusqu'à la fin de la vague).
    genre : "alerte" (orange, par défaut), "danger" (rouge) ou "info" (bleu)."""
    if genre not in MESSAGE_KINDS:
        raise RulesError(f"afficher(..., \"{genre}\") : genres possibles : {', '.join(MESSAGE_KINDS)}.")
    texte = str(texte)
    if _S.mode == "plan":
        _S.plan.append((_S.clock, "message", (texte, genre)))
    else:
        _show(texte, genre)


def _show(texte, genre="info"):
    """Shows a banner (until the end of the wave during a wave, a few seconds otherwise); 3 at most."""
    _S.messages.append([texte, None if _S.in_wave else MESSAGE_TIME, genre])
    del _S.messages[:-MAX_MESSAGES]


# --- Explaining Python errors to the student -----------------------------------------
# In this order: UnboundLocalError is a kind of NameError. {word}: the name Python complains about.
ERROR_HINTS = (
    (UnboundLocalError, "Une variable est utilisée avant d'avoir reçu une valeur.",
     "Donne-lui une valeur (variable = ...) avant la ligne qui l'utilise."),
    (NameError, "Python ne connaît pas le nom « {word} » à cet endroit du programme.",
     "Vérifie l'orthographe, ou donne-lui une valeur avant de t'en servir."),
    (TypeError, "Python mélange des types qui ne vont pas ensemble : un nombre et un texte ?",
     "Les textes s'écrivent entre guillemets, les nombres sans."),
    (ZeroDivisionError, "Une division par zéro.",
     "Vérifie le nombre par lequel tu divises : il ne doit jamais valoir 0."),
)


def _explain(exc):
    """An exception, in French for the student: (message, hint, original Python error, faulty word)."""
    if isinstance(exc, RulesError):
        return str(exc), "", "", ""
    original = f"{type(exc).__name__}: {exc}"
    word = (getattr(exc, "name", "") or "") if isinstance(exc, NameError) else ""
    for kind, message, hint in ERROR_HINTS:
        if isinstance(exc, kind):
            return message.format(word=word), hint, original, word
    return f"Python a rencontré une erreur ({type(exc).__name__}).", "", original, word


# --- Geometry ----------------------------------------------------------------------
def _center(cell):
    """Centre of a cell, in world px."""
    return pygame.Vector2(cell[0] * CELL + CELL / 2, cell[1] * CELL + CELL / 2)


def _cells_between(corners):
    """Every cell of the cable, in order, from its corners."""
    cells = [corners[0]]
    for (c1, r1), (c2, r2) in zip(corners, corners[1:]):
        dc, dr = (c2 > c1) - (c2 < c1), (r2 > r1) - (r2 < r1)
        c, r = c1, r1
        while (c, r) != (c2, r2):
            c, r = c + dc, r + dr
            cells.append((c, r))
    return cells


ROUTE = _cells_between(CORNERS)            # every cell of the cable, in order
ROUTE_PTS = [_center(c) for c in CORNERS]  # the packets go from corner to corner
ROUTE_LEN = sum((ROUTE_PTS[i + 1] - ROUTE_PTS[i]).length() for i in range(len(ROUTE_PTS) - 1))
SERVER_TOP = CORNERS[-1][1] - 2
SERVER_CELLS = {(SERVER_COL + c, SERVER_TOP + i) for c in range(2) for i in range(4)}
BLOCKED = set(ROUTE) | SERVER_CELLS


def _on_board(cell):
    """True if the cell is on the board."""
    return 0 <= cell[0] < COLS and 0 <= cell[1] < ROWS


def _decors():
    """A few components on the circuit board, on free cells away from the cable (a defense may cover them)."""
    rng = random.Random(7)
    near = {(c + dc, r + dr) for c, r in BLOCKED for dc in (-1, 0, 1) for dr in (-1, 0, 1)}
    free = [(c, r) for c in range(COLS) for r in range(ROWS) if (c, r) not in near]
    cells = rng.sample(free, min(12, len(free)))
    return [(rng.choice(("puce", "condensateur", "quartz", "led")), c, r) for c, r in cells]


DECORS = _decors()


def position_at(dist):
    """Point of the cable at a distance along it (world px)."""
    for a, b in zip(ROUTE_PTS, ROUTE_PTS[1:]):
        seg = (b - a).length()
        if dist <= seg:
            return a + (b - a) * (dist / seg)
        dist -= seg
    return pygame.Vector2(ROUTE_PTS[-1])


def _cover(cell, reach):
    """Parts of the cable within reach of a cell: [(from, to)], in distance along the cable."""
    centre, parts, step = _center(cell), [], 4.0
    d, inside = 0.0, None
    while d <= ROUTE_LEN:
        if (position_at(d) - centre).length() <= reach:
            inside = d if inside is None else inside
        elif inside is not None:
            parts.append((inside, d - step))
            inside = None
        d += step
    if inside is not None:
        parts.append((inside, ROUTE_LEN))
    return parts


# --- Records -------------------------------------------------------------------------
def _signature(data):
    """Signature of the records, so that a record edited by hand is ignored."""
    return hashlib.sha256((RECORD_KEY + json.dumps(data, sort_keys=True)).encode()).hexdigest()


def load_records():
    """All the records, {"20": {...}, "0": {...}}; empty if the file is missing or was edited by hand."""
    try:
        with open(RECORD_FILE, encoding="utf-8") as f:
            content = json.load(f)
        data = content["records"]
        return data if content.get("signature") == _signature(data) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def save_records(data):
    """Writes the records with their signature (silently ignored if the folder is read-only)."""
    try:
        with open(RECORD_FILE, "w", encoding="utf-8") as f:
            json.dump({"records": data, "signature": _signature(data)}, f)
    except OSError:
        pass


# --- Game objects ------------------------------------------------------------------
class Packet:
    """A packet on its way along the cable: its distance from the Internet, its life, its slow-down."""
    def __init__(self, kind, stats, dist=0.0, boost=1.0, speed=1.0):
        self.kind = kind
        self.hp = self.max_hp = stats["vie"] * boost
        self.speed = stats["vitesse"] * speed
        self.boss = stats.get("boss", 0)  # level of the APT (0: an ordinary packet)
        self.boss_timer = _boss_every(self.boss) / 2 if self.boss else 0.0
        self.kills = 0
        self.attack = stats["attaque"]
        self.reward = stats["recompense"]
        self.color = stats["couleur"]
        self.form = stats["forme"]
        self.big = stats["vie"] >= BIG_PACKET_HP or bool(self.boss)
        self.dist = dist
        self.slow_timer = 0.0
        self.slow_factor = 1.0
        self.slow_color = None
        self.age = 0.0

    @property
    def pos(self):
        return position_at(self.dist)

    @property
    def slowed(self):
        return self.slow_timer > 0


def _boss_every(level):
    """Seconds between two strikes of an APT of this level."""
    return BOSS["every"][min(level, 4) - 1]


class Defense:
    """A defense placed on a cell: its upgrade (path, level) and what it cost (for the sale)."""
    def __init__(self, kind, cell, price):
        self.cover = []    # parts of the cable within range: [(from, to)] in distance along the cable
        self.kind = kind
        self.cell = cell
        self.cooldown = 0.0
        self.angle = 0.0
        self.path = None   # "A" or "B" once upgraded
        self.level = 0     # 0, 1 or 2
        self.spent = price


class Game:
    """The state of a game and its rules, read from regles.py; the drawing is in ctd/rendu.py."""
    def __init__(self, ns):
        self.ns = ns
        self.error = None
        self.settings = {}
        self.anim = 0.0     # real time, for the animations (it goes on through R)
        self.buttons = {}   # defense -> its button in the bottom bar (world px), set by draw()
        self.panel = {}     # "A", "B", "V", "cadre" -> rectangles of the upgrade panel, set by draw()
        self.load_settings()
        self.diff = dict(DIFFICULTY, boss=1.0)
        self.diff.update(LEVELS[self.settings.get("niveau", "normal")])
        self.reset()

    # -- reading regles.py ---------------------------------------------------------
    def _rules_lines(self):
        """The lines of regles.py (empty if it cannot be read)."""
        try:
            with open(self.ns.get("__file__", ""), encoding="utf-8") as f:
                return f.read().split("\n")
        except OSError:
            return []

    def where(self, name):
        """Line of regles.py where a setting gets its value: (line, code)."""
        for number, text in enumerate(self._rules_lines(), start=1):
            if text.split("=")[0].strip() == name and "=" in text:
                return number, text.strip()
        return None, ""

    def excerpt(self, line):
        """Lines of regles.py around the faulty one: [(number, text)]."""
        if not line:
            return []
        lines = self._rules_lines()
        if not lines:
            return []
        first = max(1, line - 2)
        return [(n, lines[n - 1].rstrip()) for n in range(first, min(len(lines), line + 1) + 1)]

    def read(self, name, kind="number", default=None):
        """Reads a setting of regles.py, checks its type and explains the mistake in French if it is wrong."""
        if name not in self.ns:
            if default is not None:
                return default
            raise RulesError(f"Le réglage {name} a disparu de regles.py : remets la ligne {name} = ...")
        value = self.ns[name]
        if kind == "number":
            if not _is_number(value):
                raise RulesError(f"{name} doit être un nombre (sans guillemets), pas {value!r}.", *self.where(name))
            if value < 0:
                raise RulesError(f"{name} ne peut pas être négatif ({value}).", *self.where(name))
        elif kind == "color":
            if value not in PALETTE:
                raise RulesError(f"{name} = {value!r} : couleurs possibles : {', '.join(PALETTE)}.", *self.where(name))
            return PALETTE[value]
        elif kind == "text":
            if not isinstance(value, str):
                raise RulesError(f"{name} doit être un texte entre guillemets, par exemple \"Mon nom\".", *self.where(name))
        return value

    def load_settings(self):
        """Reads all the settings, the creations and the event functions of regles.py."""
        self.upgrades = {d: {v: dict(up) for v, up in paths.items()} for d, paths in BASE_UPGRADES.items()}
        self.packet_kinds = list(BASE_PACKETS)
        self.defense_kinds = list(BASE_DEFENSES)
        try:
            s = self.settings
            s["credits"] = self.read("credits_depart")
            s["vie_serveur"] = self.read("vie_serveur")
            s["nombre_vagues"] = int(self.read("nombre_vagues"))
            s["renfort"] = self.read("survie_renfort", default=0)
            s["delai"] = self.read("delai_entre_paquets")
            level = _level(self.ns.get("difficulte", "normal"))
            if level is None:
                raise RulesError("difficulte vaut \"facile\", \"normal\", \"difficile\" ou \"tres difficile\" "
                                 "(entre guillemets).", *self.where("difficulte"))
            s["niveau"] = level
            for p in BASE_PACKETS:
                s[p] = {key: self.read(f"{p}_{key}") for key in PACKET_SETTINGS}
                s[p].update(couleur=self.read(f"{p}_couleur", "color"), forme=BASE_FORMS[p])
            for d in BASE_DEFENSES:
                s[d] = {key: self.read(f"{d}_{key}") for key in DEFENSE_SETTINGS if key != "ralentissement"}
                s[d].update(ralentissement=min(self.read(f"{d}_ralentissement", default=0), MAX_SLOW),
                            couleur=self.read(f"{d}_couleur", "color"), forme=BASE_FORMS[d])
            self.load_created()
            for name in STUDENT_FUNCTIONS:
                if not callable(self.ns.get(name)):
                    raise RulesError(f"La fonction {name} a disparu de regles.py.")
        except RulesError as exc:
            self.fail(exc)

    def load_created(self):
        """Check the packets and defenses made with creer_paquet() and creer_defense()."""
        groups = (("paquet", "creer_paquet", PACKET_SETTINGS, PACKET_FORMS, MAX_CUSTOM_PACKETS, BASE_PACKETS,
                   self.packet_kinds, PACKET_NAMES),
                  ("defense", "creer_defense", DEFENSE_SETTINGS, DEFENSE_FORMS, MAX_CUSTOM_DEFENSES, BASE_DEFENSES,
                   self.defense_kinds, DEFENSE_NAMES))
        for group, func, numbers, forms, limit, base, kinds, names in groups:
            for ident, args in _S.created[group].items():
                self.settings[ident], names[ident] = self._check_creation(func, ident, args, numbers, forms,
                                                                          len(kinds) - len(base) >= limit, limit,
                                                                          ident in kinds)
                kinds.append(ident)
        self.load_upgrades()

    @staticmethod
    def _check_creation(func, ident, args, numbers, forms, full, limit, taken):
        """One packet or defense created by the student: (its settings, its name), or a RulesError."""
        def bad(message, start=f"{func}(\"{ident}\", ...) : "):
            raise RulesError(start + message, args["line"], args["code"])
        if not isinstance(ident, str) or not ident or not ident.isascii() \
                or not all(c.isalnum() or c == "_" for c in ident) or ident != ident.lower():
            bad(start=f"{func}({ident!r}, ...) : ", message="l'identifiant s'écrit entre guillemets, en minuscules, sans espace ni accent, par exemple \"cheval\".")
        if taken or ident in BASE_PACKETS + BASE_DEFENSES:
            bad("cet identifiant est déjà pris, choisis-en un autre.")
        if full:
            bad(f"{limit} créations au plus de ce genre.")
        if args["autres"]:
            bad(f"réglage inconnu : {', '.join(args['autres'])}. "
                f"Réglages possibles : nom, {', '.join(numbers)}, couleur, forme.")
        stats = {}
        for key in numbers:
            value = args[key]
            if value is None:
                bad(f"il manque {key}=...")
            if not _is_number(value) or value < 0:
                bad(f"{key} doit être un nombre positif, sans guillemets.")
            stats[key] = value
        if "ralentissement" in stats:
            stats["ralentissement"] = min(stats["ralentissement"], MAX_SLOW)
        if args["couleur"] not in PALETTE:
            bad(f"couleur=... parmi {', '.join(PALETTE)}.")
        args["forme"] = FORM_ALIASES.get(args["forme"], args["forme"])
        if args["forme"] not in forms:
            bad(f"forme=... parmi {', '.join(forms)}.")
        nom = args["nom"] if args["nom"] is not None else ident
        if not isinstance(nom, str) or not nom.strip():
            bad("nom=... est un texte entre guillemets, par exemple nom=\"Mon nom\".")
        stats["couleur"] = PALETTE[args["couleur"]]
        stats["forme"] = args["forme"]
        return stats, nom

    def load_upgrades(self):
        """Check the upgrades made with creer_amelioration()."""
        func = "creer_amelioration"
        for (defense, voie), args in _S.created["amelioration"].items():
            def bad(message, args=args):
                raise RulesError(message, args["line"], args["code"])
            start = f"{func}(\"{defense}\", \"{voie}\", ...) : "
            if defense in BASE_DEFENSES:
                bad(f"{func}(\"{defense}\", ...) : les améliorations des défenses de départ sont fixées par le jeu ; "
                    "améliore une défense que tu as créée.")
            if defense not in self.defense_kinds:
                bad(f"{func}(\"{defense}\", ...) : aucune défense ne s'appelle ainsi. Écris l'identifiant de ta "
                    "défense, celui de creer_defense, et place cette ligne après creer_defense.")
            if voie not in PATHS:
                bad(f"{func}(\"{defense}\", {voie!r}, ...) : la voie est \"A\" ou \"B\", entre guillemets.")
            if args["autres"]:
                bad(f"{func}(\"{defense}\", ...) : réglage inconnu : {', '.join(args['autres'])}. "
                    f"Réglages possibles : nom, prix, {', '.join(UPGRADE_BONUSES)}.")
            nom = args["nom"]
            if not isinstance(nom, str) or not nom.strip():
                bad(start + "il manque nom=\"...\" (un texte entre guillemets).")
            prix = args["prix"]
            if prix is None:
                bad(start + "il manque prix=...")
            if not _is_number(prix) or prix <= 0:
                bad(start + "prix doit être un nombre plus grand que 0, sans guillemets.")
            up = dict(nom=nom, prix=prix)
            for key in UPGRADE_BONUSES:
                value = args[key]
                if not _is_number(value) or value < 0:
                    bad(start + f"{key} doit être un nombre positif, sans guillemets.")
                if key == "cibles" and value != int(value):
                    bad(start + "cibles est un nombre entier (1, 2...).")
                if value:
                    up[key] = value
            if len(up) == 2:
                bad(start + f"ajoute au moins un bonus : {', '.join(k + '=...' for k in UPGRADE_BONUSES)}.")
            self.upgrades.setdefault(defense, {})[voie] = up

    def call(self, name, *args, mode="off"):
        """Call a student function; any error stops the game with an explanation.
        Returns what it returned (a number, except for vague()), or None after an error."""
        try:
            with _running(mode):
                result = self.ns[name](*args)
        except Exception as exc:  # noqa: BLE001 - every student error must be shown
            self.fail(exc)
            return None
        if name != "vague":
            if result is None:
                self.fail(RulesError(f"{name} doit se terminer par sa ligne return."))
                return None
            if not _is_number(result):
                self.fail(RulesError(f"{name} doit renvoyer un nombre, pas {result!r}."))
                return None
        return result

    def fail(self, exc):
        """Stops the game on a mistake of regles.py: the error screen shows the line, the code, a hint."""
        line, code = getattr(exc, "line", None), getattr(exc, "code", "")
        for frame in traceback.extract_tb(exc.__traceback__):
            if frame.filename.endswith("regles.py"):
                line, code = frame.lineno, (frame.line or "").strip()
        message, hint, original, word = _explain(exc)
        self.error = {"line": line, "code": code, "message": message, "hint": hint, "original": original,
                      "word": word, "excerpt": self.excerpt(line)}
        self.state = "error"
        where = f" (ligne {line})" if line else ""
        print(f"[regles.py{where}] {message}" + (f"\n  -> {hint}" if hint else ""))

    # -- game state ----------------------------------------------------------------
    def reset(self):
        """A new game (R key): credits, life, defenses, waves back to the start."""
        self.credits = self.settings.get("credits", 0)
        self.server_hp = self.settings.get("vie_serveur", 0)
        self.wave = 0
        self.packets = []
        self.defenses = {}
        self.beams = []    # [(from, to, colour, seconds left)]
        self.plan = []     # [(time, "packet" | "message", value)] of the wave in progress
        self.clock = 0.0
        self.blocked = 0
        self.leaked = 0
        self.record_beaten = False
        self.boost = 1.0        # survival: life x boost, wave after wave
        self.speed_boost = 1.0
        self.wave_boost = 1.0   # life x wave_boost for the packets of the wave
        self.destroyed = 0
        self.ruins = {}    # cell of a destroyed defense -> waves before it can be built again
        self.toughness = 1.0
        self.copies = 1.0
        self.planned = []
        self.last = None   # (power of the defenses, life of the wave) of the last wave, for the director
        self.reached = []  # share of the cable each packet of the wave reached (1: the server)
        self.leaked_attack = 0
        self.boss_message = None
        self.effects = []  # [name, colour, x, y, age]
        self.flash = 0.0
        _S.messages.clear()
        _S.in_wave = False
        self.countdown = None   # seconds before the next wave starts on its own
        self.wave_banner = None
        _S.live.clear()
        self.state = "error" if self.error else "build"

    @property
    def n_waves(self):
        """Waves to hold (nombre_vagues; 0 = survival)."""
        return self.settings.get("nombre_vagues", 20)

    @property
    def survival(self):
        """True in survival mode (nombre_vagues = 0)."""
        return self.n_waves == 0

    @property
    def playing(self):
        """True while the player can build (between waves and during a wave)."""
        return self.state in ("build", "wave")

    def opening(self):
        """Waves left as vague() plans them: DIFFICULTY["opening"], fewer in a short game."""
        n = self.n_waves
        return min(self.diff["opening"], math.ceil(0.15 * n)) if n > 0 else self.diff["opening"]

    def spawn_live(self, dist):
        """Packets sent with envoyer() from an event appear where the event happened."""
        dropped = False
        for i, kind in enumerate(_S.live):
            if len(self.packets) >= MAX_PACKETS:
                dropped = True
                break
            self.packets.append(Packet(kind, self.settings[kind], max(0.0, dist - LIVE_GAP * i), self.boost,
                                       self.speed_boost))
        _S.live.clear()
        if dropped:
            _show(f"Plus de {MAX_PACKETS} paquets à l'écran : les suivants sont ignorés.")

    def defense_available(self, kind):
        """True if this defense exists (base or created)."""
        return kind in self.defense_kinds

    def can_build(self, cell):
        """True if a defense could go on this cell: on the board, free, not on the cable, not a ruin."""
        return (_on_board(cell) and cell not in BLOCKED and cell not in self.defenses
                and cell not in self.ruins)

    def can_place(self, kind, cell):
        """True if the defense can go on this cell: free, not on the cable, not a ruin, and affordable."""
        return (self.playing and self.can_build(cell)
                and self.defense_available(kind) and self.credits >= self.settings[kind]["prix"])

    def place(self, kind, cell):
        """Places a defense and pays for it; computes the parts of the cable within its range."""
        if not self.can_place(kind, cell):
            return False
        self.credits -= self.settings[kind]["prix"]
        d = self.defenses[cell] = Defense(kind, cell, self.settings[kind]["prix"])
        d.cover = _cover(cell, self.stats(d)["portee"])
        return True

    # -- upgrades and selling --------------------------------------------------------
    def stats(self, d):
        """Settings of a placed defense, with its upgrade bonuses."""
        st = dict(self.settings[d.kind])
        st["cibles"] = 1
        if d.level:
            up = self.upgrades[d.kind][d.path]
            for key in UPGRADE_BONUSES:
                st[key] = st.get(key, 0) + up.get(key, 0) * d.level
            st["ralentissement"] = min(st["ralentissement"], MAX_SLOW)
        return st

    def upgrade_offer(self, d, voie):
        """What the upgrade panel shows for a path: (upgrade or None, price, state).
        state: "ok", "max" (level 2 reached), "closed" (the other path was chosen), "none" (no upgrade)."""
        up = self.upgrades.get(d.kind, {}).get(voie)
        if up is None:
            return None, 0, "none"
        if d.path not in (None, voie):
            return up, up["prix"], "closed"
        if d.level >= MAX_LEVEL:
            return up, 0, "max"
        return up, up["prix"] * (LEVEL2_PRICE if d.level else 1), "ok"

    def stats_after(self, d, voie):
        """Settings the defense would have after buying the next level of this path (None if not possible)."""
        _, _, state = self.upgrade_offer(d, voie)
        if state != "ok":
            return None
        nxt = Defense(d.kind, d.cell, d.spent)
        nxt.path, nxt.level = voie, d.level + 1
        return self.stats(nxt)

    def upgrade(self, cell, voie):
        """Buys the next level of an upgrade path, if allowed and affordable."""
        d = self.defenses.get(cell)
        if d is None or not self.playing:
            return False
        _, price, state = self.upgrade_offer(d, voie)
        if state != "ok" or self.credits < price:
            return False
        self.credits -= price
        d.spent += price
        d.path, d.level = voie, d.level + 1
        d.cover = _cover(cell, self.stats(d)["portee"])
        return True

    def sale_price(self, d):
        """What selling a defense gives back (SELL_RATE of what it cost)."""
        return int(d.spent * SELL_RATE)

    def sell(self, cell):
        """Sells a defense: credits back, the cell is free again."""
        d = self.defenses.get(cell)
        if d is None or not self.playing:
            return False
        self.credits += self.sale_price(d)
        del self.defenses[cell]
        return True

    # -- waves -------------------------------------------------------------------------
    def start_wave(self):
        """Starts the next wave: the events and vague() of regles.py plan it, then the engine hardens it."""
        if self.state != "build" or (not self.survival and self.wave >= self.n_waves):
            return False
        self.wave += 1
        self.countdown = None
        _S.in_wave = True
        start = self.diff["opening"] + self.diff["survival_delay"]
        if self.survival and self.wave > start and self.settings["renfort"] > 0:
            self.boost = (1 + self.diff["survival"] * self.settings["renfort"] / 100) ** (self.wave - start)
            _show(_decimal(f"Les attaquants se renforcent : vie x{self.boost:.1f}"))
        _S.new_plan(self.settings["delai"])
        bonus = self.call("quand_vague_commence", self.wave, mode="plan")
        if bonus is None:
            return False
        self.credits += bonus
        self.call("vague", self.wave, mode="plan")
        if self.state == "error":
            return False
        self.plan = sorted(_S.plan, key=lambda item: item[0])
        self.harden()
        self.wave_banner = self.banner()
        self.clock = 0.0
        self.state = "wave"
        return True

    def end_wave(self):
        """The messages of the wave fade out; the next wave starts on its own after a short break."""
        _S.in_wave = False
        for m in _S.messages:
            if m[1] is None:
                m[1] = MESSAGE_FADE
        self.wave_banner = None
        self.boss_message = None
        self.ruins = {c: n - 1 for c, n in self.ruins.items() if n > 1}
        if self.state == "build":   # normal mode and survival: the next wave starts on its own
            self.countdown = AUTO_DELAY

    # -- difficulty ------------------------------------------------------------------
    def boss_level(self, wave=None):
        """Level of the APT of this wave (1, 2, 3...), 0 if there is none."""
        wave = self.wave if wave is None else wave
        n = self.n_waves
        if n <= 0:
            every = BOSS["survival_every"]
            return wave // every if wave % every == 0 else 0
        first = self.opening() + 2   # never during the opening
        waves = []
        for k in range(1, 5):
            w = max(first, math.ceil(n * k / 4), waves[-1] + 1 if waves else 0)
            if w <= n:
                waves.append(w)
        return waves.index(wave) + 1 if wave in waves else 0

    def harden(self):
        """Makes the wave planned by vague() harder, according to the progress and to the defenses:
        more packets, faster, tougher (at least the floor, more if the defenses can take it), and the APT."""
        after = max(0, self.wave - self.opening())   # waves after the opening (0 during the opening)
        self.planned = [v for _, what, v in self.plan if what == "packet"]   # what vague() sent (the banner shows it)
        self.copies = 1 + self.diff["copies"] * (after / 18) ** 1.6
        self.plan = self._multiplied(self.plan, self.copies, random.Random(self.wave * 7919 + len(self.defenses)))
        self.speed_boost = 1 + self.diff["speed"] * min(1.0, after / 25)
        life = sum(self.settings[v]["vie"] for _, what, v in self.plan if what == "packet")
        power = sum(self.power(d) for d in self.defenses.values())
        floor = 1 + self.diff["floor"] * after
        toughness = self._directed(power, life, floor) if after > 0 else floor
        # survival: survie_renfort raises the floor, wave after wave, until the defenses give way
        self.toughness = max(floor * self.boost, toughness)
        self.last = (power, life)
        self.reached = []
        self.leaked_attack = 0
        self.wave_boost = self.toughness
        level = self.boss_level()
        if level:
            self._add_apt(level, life)

    def _multiplied(self, plan, copies, rng):
        """The plan with each packet sent `copies` times (on average), spread over the delay between packets."""
        out = []
        for when, what, value in plan:
            if what != "packet":
                out.append((when, what, value))
                continue
            n = int(copies) + (1 if rng.random() < copies - int(copies) else 0)
            for j in range(n):
                out.append((when + j * self.settings["delai"] / n, what, value))
        return sorted(out, key=lambda item: item[0])

    def _directed(self, power, life, floor):
        """The director: the toughness that keeps the wave tight, from how far the last wave got
        and from the changes since (defense power, life of the wave). The floor if it cannot tell."""
        if not (self.last and self.last[0] > 0 and power > 0 and life > 0 and self.reached):
            return floor
        last_power, last_life = self.last
        reached = sorted(self.reached)[int(0.9 * (len(self.reached) - 1))]
        correction = (self.diff["target"] / max(0.05, reached)) ** self.diff["react"]
        if self.leaked_attack:   # what got through counts double: the director eases off
            correction = min(correction, 1 - 2 * self.leaked_attack / max(1, self.settings["vie_serveur"]))
        correction = min(1.5, max(0.7, correction))
        return self.toughness * (power / last_power) / (life / last_life) * correction

    def _add_apt(self, level, life):
        """Adds the APT in the middle of the wave: its life grows with the wave's and with its level."""
        base = BOSS["life"] * self.diff["boss"] * (1 + BOSS["growth"] * (level - 1))
        self.settings["apt"] = dict(vie=max(100 * level, base * life * self.toughness),
                                    vitesse=self.settings["spam"]["vitesse"] * BOSS["speed"], attaque=BOSS["attack"],
                                    recompense=50 * level, couleur=PALETTE[BOSS["colour"]], forme=BOSS["form"],
                                    boss=level)
        middle = self.plan[len(self.plan) // 2][0] if self.plan else 0
        self.plan.append((middle, "packet", "apt"))
        self.plan.sort(key=lambda item: item[0])

    def power(self, d):
        """Damage a defense can deal to a packet passing by (an estimate: the director only uses its changes)."""
        st = self.stats(d)
        return st["degats"] * st["cadence"] * st["cibles"] * sum(b - a for a, b in d.cover) / (1 - st["ralentissement"])

    def banner(self):
        """The banner of the wave: what is coming, coloured by the worst attack among the packets."""
        counts = {}   # what the student's vague() sent: the extra copies of the engine are shown apart
        for value in self.planned + (["apt"] if self.boss_level() else []):
            counts[value] = counts.get(value, 0) + 1
        if not counts:
            return (f"Vague {self.wave} : rien en approche", "menace-jaune")   # a vague() that sends nothing
        level = counts.pop("apt", 0) and self.boss_level()
        worst = max([self.settings[k]["attaque"] for k in counts] or [0])
        kind = "menace-noir" if level else next(name for limit, name in THREATS if worst <= limit)
        order = sorted(counts, key=lambda k: -self.settings[k]["attaque"])  # the worst first
        parts = [f"{counts[k]} {PACKET_NAMES.get(k, k)}" for k in order]
        if len(parts) > 3:
            parts = parts[:3] + ["…"]
        title = f"Survie, vague {self.wave}" if self.n_waves <= 0 else f"Vague {self.wave}/{self.n_waves}"
        text = f"{title} : " + (f"APT niveau {level} + " if level else "") + ", ".join(parts)
        if self.copies > 1.05:
            text += _decimal(f" · nombre ×{self.copies:.1f}")
        if self.toughness > 1.05:
            text += _decimal(f" · résistance ×{self.toughness:.1f}")
        return (text, kind)

    # -- one step of the game ----------------------------------------------------------
    def update(self, dt):
        """One step of the game (dt seconds): spawning, moving, the APT, shooting, end of the wave."""
        self.beams = [(a, b, col, t - dt) for a, b, col, t in self.beams if t - dt > 0]
        for m in _S.messages:
            if m[1] is not None:
                m[1] -= dt
        _S.messages[:] = [m for m in _S.messages if m[1] is None or m[1] > 0]
        if self.state == "build" and self.countdown is not None:
            self.countdown -= dt
            if self.countdown <= 0:
                self.start_wave()
                return
        for e in self.effects:
            e[4] += dt
        self.effects = [e for e in self.effects if e[4] < EFFECTS[e[0]][0] * EFFECTS[e[0]][1]]
        self.flash = max(0.0, self.flash - dt)
        for p in self.packets:
            p.age += dt
        if self.state != "wave":
            return
        self.clock += dt
        self._release_planned()
        if not self._move_packets(dt):
            return   # the server fell
        self._boss_strikes(dt)
        if not self._shoot(dt):
            return   # regles.py failed
        if not self.plan and not self.packets:
            self._finish_wave()

    def _release_planned(self):
        """The packets and messages of the plan whose time has come (a packet waits if the board is full)."""
        while self.plan and self.plan[0][0] <= self.clock:
            _, what, value = self.plan.pop(0)
            if what == "message":
                _show(*value)
            elif len(self.packets) < MAX_PACKETS:
                boost = self.boost if value == "apt" else self.wave_boost
                self.packets.append(Packet(value, self.settings[value], boost=boost, speed=self.speed_boost))
            else:   # the board is full: the packet waits
                self.plan.insert(0, (self.clock, what, value))
                break

    def _move_packets(self, dt):
        """Moves the packets along the cable; those that reach the server hit it. False if it fell."""
        for p in list(self.packets):
            if p.slowed:
                p.slow_timer -= dt
            p.dist += p.speed * (p.slow_factor if p.slowed else 1.0) * dt
            if p.dist >= ROUTE_LEN:
                self.reached.append(1.0)
                self.leaked_attack += p.attack
                self.packets.remove(p)
                self.server_hp = max(0, self.server_hp - p.attack)
                self.leaked += 1
                self.flash = FLASH_TIME
                if self.server_hp <= 0:
                    self.state = "lost"
                    self.end_wave()
                    self.save_record()
                    return False
        return True

    def _boss_strikes(self, dt):
        """Each APT strikes now and then, until it has destroyed its share of defenses."""
        for p in self.packets:
            if p.boss and p.kills < BOSS["kills"] + p.boss:
                p.boss_timer -= dt
                if p.boss_timer <= 0:
                    p.boss_timer = _boss_every(p.boss)
                    self.boss_strike(p)

    def _shoot(self, dt):
        """Every ready defense shoots at the packets in range, the most advanced first. False if regles.py failed."""
        dists = self._sorted_dists()
        for d in list(self.defenses.values()):
            stats = self.stats(d)
            d.cooldown -= dt
            if d.cooldown > 0 or stats["cadence"] <= 0:
                continue
            targets = []   # in range, the most advanced first
            for a, b in reversed(d.cover):
                i, j = bisect.bisect_left(dists, a), bisect.bisect_right(dists, b)
                targets += [p for p in reversed(self.packets[i:j]) if p.hp > 0]
                if len(targets) >= stats["cibles"]:
                    break
            if not targets:
                continue
            origin = _center(d.cell)
            d.cooldown = 1 / stats["cadence"]
            aim = targets[0].pos - origin
            d.angle = -math.degrees(math.atan2(aim.y, aim.x))
            for target in targets[:int(stats["cibles"])]:
                if target in self.packets and not self.hit(d, stats, origin, target):
                    return False
            dists = self._sorted_dists()   # the shot may have removed packets or sent new ones (envoyer)
        return True

    def _sorted_dists(self):
        """Sorts the packets along the cable and returns their distances (for bisect, in _shoot)."""
        self.packets.sort(key=lambda p: p.dist)
        return [p.dist for p in self.packets]

    def _finish_wave(self):
        """All the packets of the wave are gone: quand_vague_finie(), then the next wave, or the victory."""
        bonus = self.call("quand_vague_finie", self.wave, self.server_hp)
        if bonus is None:
            return
        self.credits += bonus
        self.state = "won" if not self.survival and self.wave >= self.n_waves else "build"
        if self.state == "won":
            self.save_record()
        self.end_wave()

    def boss_strike(self, boss):
        """The APT destroys the nearest defense within its reach: the defense is lost, its cell is a ruin."""
        pos = boss.pos
        near = [((_center(c) - pos).length(), c) for c in self.defenses]
        near = [(dist, c) for dist, c in near if dist <= BOSS["reach"] * CELL]
        if not near:
            return
        if boss.kills >= len(self.defenses) // 4:   # never more than a quarter of the defenses in place
            return
        cell = min(near)[1]
        boss.kills += 1
        d = self.defenses.pop(cell)
        self.ruins[cell] = self.diff["ruin"]
        c = _center(cell)
        self.effects.append(["effet-disparition", self.settings[d.kind]["couleur"], c.x, c.y, 0.0])
        self.flash = FLASH_TIME
        self.destroyed += 1
        text = f"APT : {DEFENSE_NAMES[d.kind]} détruit !"
        if self.boss_message in _S.messages:
            self.boss_message[0] = text
        else:
            _show(text, "danger")
            self.boss_message = _S.messages[-1]

    def hit(self, d, stats, origin, target):
        """One shot of defense d on target. Returns None if regles.py failed."""
        damage = self.call("quand_paquet_touche", d.kind, target.kind, stats["degats"], mode="live")
        if damage is None:
            return None
        self.spawn_live(target.dist)
        target.hp -= damage
        if stats["ralentissement"] > 0:
            target.slow_timer = SLOW_TIME
            target.slow_factor = 1 - stats["ralentissement"]
            target.slow_color = stats["couleur"]
        self.beams.append((origin, target.pos, stats["couleur"], BEAM_TIME))
        self.effects.append(["effet-impact", stats["couleur"], target.pos.x, target.pos.y, 0.0])
        if target.hp <= 0:
            self.reached.append(target.dist / ROUTE_LEN)
            self.packets.remove(target)
            self.effects.append(["effet-disparition", target.color, target.pos.x, target.pos.y, 0.0])
            self.blocked += 1
            reward = self.call("quand_paquet_bloque", target.kind, target.reward, mode="live")
            if reward is None:
                return None
            self.spawn_live(target.dist)
            self.credits += reward
        return True

    # -- records ---------------------------------------------------------------------
    def waves_held(self):
        """Waves fully held (the current one does not count if the server fell during it)."""
        return self.wave - 1 if self.state == "lost" else self.wave

    def record_key(self):
        """Key of the record: the number of waves ("0" for survival) and the level: "20-normal"."""
        return f"{self.n_waves}-{self.settings.get('niveau', 'normal')}"

    def load_record(self):
        """Best result for this number of waves: {"vagues": waves held, "vie": life left (if won)} or None."""
        return load_records().get(self.record_key())

    def save_record(self):
        """At the end of a game: keeps the result if it beats the record (more waves, then more life left)."""
        result = {"vagues": self.waves_held(), "vie": self.server_hp if self.state == "won" else 0}
        best = self.load_record()
        if result["vagues"] <= 0 or (best and (best["vagues"], best["vie"]) >= (result["vagues"], result["vie"])):
            return
        self.record_beaten = True
        records = load_records()
        records[self.record_key()] = result
        save_records(records)

    def record_text(self, record=None):
        """The record, in words: "14 vagues" (survival), "20/20, vie 18" or "vague 14/20" (normal mode)."""
        record = self.load_record() if record is None else record
        if not record:
            return "aucun"
        n = self.n_waves
        if n <= 0:
            return f"{record['vagues']} vagues"
        if record["vagues"] >= n:
            return f"{n}/{n}, vie {record['vie']}"
        return f"vague {record['vagues']}/{n}"

    # -- drawing (ctd/rendu.py does the work) ---------------------------------------
    def defense_list(self):
        """The defenses of the bottom bar, in key order (1 to 6)."""
        return [dict(nom=DEFENSE_NAMES[k], forme=self.settings[k]["forme"], couleur=self.settings[k]["couleur"],
                     prix=self.settings[k]["prix"]) for k in self.defense_kinds]

    def effect_text(self, up):
        """Bonus of an upgrade, in words: "Dégâts +8", "Ralentissement +15 %"."""
        parts = []
        for key, label, unit in UPGRADE_LABELS:
            if up.get(key):
                value = up[key] * 100 if key == "ralentissement" else up[key]
                parts.append(f"{label} +{value:g}{unit}")
        return " · ".join(parts)

    def draw(self, view, R, selected=None, hover=None, speed=1, button_hover=None, focus=None, panel_hover=None):
        """Draw the game on view (a surface of the world size × R.k). Returns the buttons (world px)."""
        if not hasattr(R, "board"):
            R.board = type(R)(R.k / B)
        self.buttons = {}
        self.panel = {}
        if self.state == "error":
            self._draw_error(view, R)
            return self.buttons
        focused = self.defenses.get(focus) if focus else None
        self._draw_board(view, R.board, selected, hover, focused)
        if focused and self.playing:
            self.panel = self._draw_panel(view, R, focused, panel_hover)
        self._draw_hud(view, R, selected, speed, button_hover)
        return self.buttons

    def _draw_error(self, view, R):
        """The error screen: the faulty line of regles.py, its word (or the whole line) underlined."""
        e = self.error
        word, col, length = e["word"], 0, 0
        text = next((txt for n, txt in e["excerpt"] if n == e["line"]), "")
        if word and word in text:
            col, length = text.index(word), len(word)
        elif text.strip():
            col = len(text) - len(text.lstrip())
            length = len(text.strip())
        R.ecran_erreur(view, e["line"], e["excerpt"], col, length, e["message"], e["hint"], e["original"])

    def _draw_board(self, view, Rb, selected, hover, focused):
        """The board: cable, server, ruins, defenses, what the mouse points at, shots, packets, effects."""
        Rb.plateau(view, ROUTE, self.anim, decors=DECORS)
        Rb.serveur(view, SERVER_COL, SERVER_TOP, self.server_hp, self.settings["vie_serveur"], self.flash > 0)
        for cell, waves in self.ruins.items():
            Rb.ruine(view, *cell, waves)
        building = selected in self.defense_kinds and self.playing
        if building:
            Rb.cases_libres(view, [(c, r) for c in range(COLS) for r in range(ROWS)
                                   if (c, r) not in BLOCKED and (c, r) not in self.defenses])
        if focused:
            st = self.stats(focused)
            Rb.portee(view, st["couleur"], *focused.cell, st["portee"] / CELL)
        for d in self.defenses.values():
            stats = self.settings[d.kind]
            Rb.defense(view, stats["forme"], stats["couleur"], *d.cell,
                       angle=d.angle if stats["forme"] == "tourelle" else 0, voie=d.path, niveau=d.level, temps=self.anim)
            if d is focused:
                Rb.selection(view, *d.cell)
        if hover and self.playing and _on_board(hover):
            occupied = self.defenses.get(hover)
            if occupied and occupied is not focused:
                st = self.stats(occupied)
                Rb.portee(view, st["couleur"], *hover, st["portee"] / CELL)
            elif hover not in BLOCKED and building:
                st = self.settings[selected]
                Rb.portee(view, st["couleur"], *hover, st["portee"] / CELL)
                Rb.defense(view, st["forme"], st["couleur"], *hover, fantome=True)
            if building:
                Rb.case_survol(view, hover[0], hover[1], self.can_place(selected, hover))
        for a, b, color, _ in self.beams:
            Rb.tir(view, color, (a.x * B, a.y * B), (b.x * B, b.y * B))
        for p in self.packets:
            pos = p.pos
            Rb.paquet(view, p.form, p.color, pos.x * B, pos.y * B, max(0, p.hp) / p.max_hp, p.big, p.age,
                      p.slow_color if p.slowed else None, boss=p.boss, portee_boss=BOSS["reach"])
        for name, color, x, y, age in self.effects:
            frames, step = EFFECTS[name]
            Rb.effet(view, f"{name}-f{min(frames, int(age / step) + 1)}", color, x * B, y * B)

    def _draw_panel(self, view, R, focused, panel_hover):
        """The upgrade panel of the chosen defense; returns its rectangles."""
        c = _center(focused.cell)
        offers = []
        for voie in PATHS:
            up, price, state = self.upgrade_offer(focused, voie)
            offers.append((voie, up, price, state, self.effect_text(up) if up else ""))
        after = self.stats_after(focused, panel_hover) if panel_hover in PATHS else None
        return R.panneau_amelioration(view, c.x, c.y, DEFENSE_NAMES[focused.kind],
                                      self.settings[focused.kind]["couleur"], focused.level, focused.path,
                                      offers, self.credits, self.sale_price(focused), panel_hover,
                                      self.stats(focused), after)

    def _help_lines(self, speed):
        """The two help lines of the bottom bar."""
        help2 = f"F : vitesse x{speed}     R : rejouer"
        if self.state == "build" and self.countdown is not None:
            return (f"Vague {self.wave + 1} dans {math.ceil(self.countdown)} s",
                    f"Espace : tout de suite     F : vitesse x{speed}     R : rejouer")
        if self.state == "build":
            return f"Espace : lancer la vague {self.wave + 1}", help2
        if self.state == "wave":
            return f"Vague {self.wave} en cours", help2
        return "", help2

    def _draw_hud(self, view, R, selected, speed, button_hover):
        """Banners, bottom bar (sets self.buttons), record, end screen."""
        shown = [(txt, kind, 255 if left is None else int(255 * min(1.0, left / 0.5)))
                 for txt, left, kind in _S.messages]
        if self.wave_banner:
            shown = [self.wave_banner + (255,)] + shown[-2:]
        R.bandeaux(view, shown)
        help1, help2 = self._help_lines(speed)
        wave = str(self.wave) if self.survival else f"{self.wave}/{self.n_waves}"
        index = self.defense_kinds.index(selected) if selected in self.defense_kinds else None
        rects = R.barre(view, self.server_hp, self.settings["vie_serveur"], self.credits, wave, self.defense_list(),
                        index, button_hover, help1, help2, "SURVIE" if self.survival else "VAGUE")
        if self.playing:
            n = self.n_waves
            level = LEVEL_NAMES[self.settings.get("niveau", "normal")]
            R.record(view, (f"RECORD SURVIE · {level} : " if n <= 0 else f"RECORD {n} VAGUES · {level} : ")
                     + self.record_text())
        self.buttons = dict(zip(self.defense_kinds, rects))
        if self.state in ("won", "lost"):
            R.ecran_fin(view, self.state == "won", self.survival, self.waves_held(), self.record_beaten,
                        self.record_text(), total=self.n_waves)


# --- Window ---------------------------------------------------------------------------
class Screen:
    """The window: full screen at the desktop resolution, or a window.
    The world (1920 × 1080) is drawn at scale k, centred (thin bands if the screen is not 16:9)."""

    def __init__(self, full):
        self.full = full
        self.desktop = pygame.display.get_desktop_sizes()[0]
        self.apply()

    def apply(self):
        """Opens the window (full screen or not) and creates the renderer at the right scale."""
        from ctd.rendu import Rendu
        if self.full:
            # (0, 0) + FULLSCREEN: real full screen at the desktop resolution (no mode change),
            # above the taskbar; Alt+Tab still brings Thonny back.
            self.surface = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            os.environ["SDL_VIDEO_WINDOW_POS"] = "center"
            k = min(1.0, 0.9 * self.desktop[0] / WIDTH, 0.85 * self.desktop[1] / HEIGHT)
            size = (round(WIDTH * k), round(HEIGHT * k))
            self.surface = pygame.display.set_mode(size)
        w, h = self.surface.get_size()
        self.k = min(w / WIDTH, h / HEIGHT)
        self.view = pygame.Surface((round(WIDTH * self.k), round(HEIGHT * self.k))).convert()
        self.ox, self.oy = (w - self.view.get_width()) // 2, (h - self.view.get_height()) // 2
        self.R = Rendu(self.k)

    def toggle(self):
        """F11: full screen or window."""
        self.full = not self.full
        self.apply()

    def to_world(self, pos):
        """Screen point (mouse) -> world point."""
        return ((pos[0] - self.ox) / self.k, (pos[1] - self.oy) / self.k)

    def show(self):
        """Puts the drawn image on the screen."""
        self.surface.fill((0, 0, 0))
        self.surface.blit(self.view, (self.ox, self.oy))
        pygame.display.flip()


# --- Keyboard and mouse ---------------------------------------------------------------
class Controls:
    """What the player does with the keyboard and the mouse.
    selected: the chosen defense (None: nothing in hand), released once placed;
    focus: the cell of the placed defense whose upgrade panel is open (None: no panel)."""

    def __init__(self, game, screen):
        self.game, self.screen = game, screen
        self.selected = self.focus = None
        self.speed = 1
        self.running = True
        self.hover = self.button_hover = self.panel_hover = None
        self.mouse = (0.0, 0.0)

    def point(self):
        """Reads the mouse: the cell, the bottom bar button and the panel button under it."""
        game = self.game
        wx, wy = self.mouse = self.screen.to_world(pygame.mouse.get_pos())
        self.hover = (int(wx // CELL), int(wy // CELL)) if 0 <= wx < WIDTH and 0 <= wy < ROWS * CELL else None
        self.button_hover = self.panel_hover = None
        for key, rect in game.panel.items():
            if key != "cadre" and rect.collidepoint(wx, wy):
                self.panel_hover = key
        for i, kind in enumerate(game.defense_kinds):
            rect = game.buttons.get(kind)
            if rect and rect.collidepoint(wx, wy):
                self.button_hover = i

    def choose(self, kind):
        """Takes a defense in hand (or puts it back if it was already in hand); closes the panel."""
        self.selected = None if self.selected == kind else kind
        self.focus = None

    def sell(self):
        self.game.sell(self.focus)
        self.focus = None

    def handle(self, event):
        """One event of pygame."""
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            self.key(event)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            self.selected = self.focus = None
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.click()

    def key(self, event):
        game, char = self.game, event.unicode
        if event.key == pygame.K_ESCAPE:
            if self.focus:
                self.focus = None
            else:
                self.running = False
        elif self.focus and char.lower() in ("a", "b"):
            game.upgrade(self.focus, char.upper())
        elif self.focus and char.lower() == "v":
            self.sell()
        elif event.key == pygame.K_SPACE:
            game.start_wave()
        elif event.key == pygame.K_F11:
            self.screen.toggle()
        elif event.key == pygame.K_f:
            self.speed = SPEEDS[self.speed]
        elif event.key == pygame.K_r and game.state != "error":
            game.reset()
            self.focus = None
        elif char and (char in DEFENSE_KEYS[0] or char in DEFENSE_KEYS[1]):
            index = (DEFENSE_KEYS[0] if char in DEFENSE_KEYS[0] else DEFENSE_KEYS[1]).find(char)
            if index < len(game.defense_kinds):
                self.choose(game.defense_kinds[index])

    def click(self):
        game, panel, hover = self.game, self.game.panel, self.hover
        if self.focus and panel.get("cadre") and panel["cadre"].collidepoint(*self.mouse):
            for key in ("A", "B", "V"):
                if panel.get(key) and panel[key].collidepoint(*self.mouse):
                    if key == "V":
                        self.sell()
                    else:
                        game.upgrade(self.focus, key)
        elif hover:
            if self.selected and game.place(self.selected, hover):
                self.selected = None
            elif hover in game.defenses:
                self.selected = None
                self.focus = None if self.focus == hover else hover
            else:
                self.focus = None
        elif self.button_hover is not None:
            self.choose(game.defense_kinds[self.button_hover])
        else:
            self.focus = None


def lancer(ns):
    """Lance le jeu avec les règles de regles.py."""
    pygame.init()
    pygame.display.set_caption("CTD - Cyber Tower Defense")
    full = ns.get("plein_ecran", True)
    screen = Screen(full if isinstance(full, bool) else True)
    clock = pygame.time.Clock()
    game = Game(ns)
    if not isinstance(full, bool) and not game.error:
        game.fail(RulesError("plein_ecran vaut True ou False (sans guillemets).", *game.where("plein_ecran")))
    ctl = Controls(game, screen)
    while ctl.running:
        dt = clock.tick(FPS) / 1000
        ctl.point()
        for event in pygame.event.get():
            ctl.handle(event)
        game.anim += dt  # real time: the cable's beam keeps its pace whatever the game speed
        for _ in range(ctl.speed):
            game.update(dt)
        if ctl.focus and ctl.focus not in game.defenses:
            ctl.focus = None
        game.draw(screen.view, screen.R, ctl.selected, ctl.hover, ctl.speed, ctl.button_hover, ctl.focus,
                  ctl.panel_hover)
        screen.show()
    pygame.quit()
