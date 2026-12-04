# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Florent « fls » Sautour et Sébastien « sebthar » Tharaud
#
# check.py : fait le point sur les missions des ateliers ap08 (1 à 4) et ap09 (5 à 10), Cyber Tower Defense.
#   Thonny   : ouvre ce fichier, F5, puis tape le numéro de la mission, ap08 ou ap09 (Entrée = toutes).
#   Terminal : python3 check.py 3     (une mission)     python3 check.py ap08     (l'atelier et ses commits)
# Il lit regles.py et rapport.txt sans rien modifier, et ne lance pas le jeu.

import contextlib
import hashlib
import inspect
import io
import os
import runpy
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "regles.py")
REPORT = os.path.join(HERE, "rapport.txt")
sys.path.insert(0, HERE)
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

if sys.stdout.isatty():
    G, R, B, D, N = "\033[32m", "\033[31m", "\033[1m", "\033[2m", "\033[0m"
else:
    G = R = B = D = N = ""

# --- Loading regles.py without starting the game ------------------------------------
engine = None
ns = None
load_error = ""
pygame_ok = True

try:
    import engine  # noqa: E402  (imports pygame)
    engine.lancer = lambda _ns: None
except ImportError as exc:
    pygame_ok = "pygame" not in str(exc)
    load_error = str(exc)

if engine is not None:
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            ns = runpy.run_path(RULES, run_name="regles")
            game = engine.Game(ns)
        if game.error:
            line = f" (ligne {game.error['line']})" if game.error["line"] else ""
            load_error = game.error["message"] + line
            ns = None
    except Exception as exc:  # noqa: BLE001 - any student error
        tb = exc.__traceback__
        line = ""
        while tb:
            if tb.tb_frame.f_code.co_filename.endswith("regles.py"):
                line = f" (ligne {tb.tb_lineno})"
            tb = tb.tb_next
        if isinstance(exc, SyntaxError):
            load_error = (f"erreur de syntaxe, ligne {exc.lineno} : guillemets, parenthèse, "
                          "deux-points ou décalage oubliés ?")
        else:
            load_error = f"{type(exc).__name__} : {exc}{line}"
        ns = None


def report():
    """The answers of rapport.txt, as a dict key -> value."""
    values = {}
    try:
        with open(REPORT, encoding="utf-8") as f:
            for raw in f:
                if "=" in raw:
                    key, value = raw.split("=", 1)
                    values[key.strip().lower()] = value.strip()
    except OSError:
        pass
    return values


def answer(key, digest):
    """True if the value of key in the report has this fingerprint (spaces ignored, ';' read as ',')."""
    value = report().get(key, "")
    value = "".join(value.lower().replace(";", ",").split())
    return bool(value) and hashlib.sha256(value.encode()).hexdigest() == digest


def plan(name, *args):
    """Run a planning function (vague, quand_vague_commence): packets sent, messages, returned value."""
    engine._S.new_plan()
    with engine._running("plan"), contextlib.redirect_stdout(io.StringIO()):
        result = ns[name](*args)
    packets = [v for _, what, v in engine._S.plan if what == "packet"]
    messages = [v[0] if isinstance(v, tuple) else v for _, what, v in engine._S.plan if what == "message"]
    return packets, messages, result


def live(name, *args):
    """Run an event that may send packets on the spot: returned value, packets sent."""
    engine._S.live.clear()
    with engine._running("live"), contextlib.redirect_stdout(io.StringIO()):
        result = ns[name](*args)
    spawned = list(engine._S.live)
    engine._S.live.clear()
    return result, spawned


def var(name):
    """Value of a variable of regles.py (None if missing)."""
    return ns.get(name) if ns else None


def number(name):
    """Value of a numeric setting of regles.py (None if it is not a number)."""
    value = var(name)
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def source(name):
    """Source code of a function of regles.py."""
    try:
        return inspect.getsource(ns[name])
    except (OSError, TypeError, KeyError):
        return ""


def count(kind, packets):
    """How many packets of this kind in a planned wave."""
    return sum(1 for p in packets if p == kind)


def every_wave(test, waves=range(1, 11)):
    """True if a check holds for each wave number given."""
    return all(test(n) for n in waves)


# --- Missions -------------------------------------------------------------------------
# Each check: (label, function returning True/False, hint shown if it fails)

def rules_ok():
    """True if regles.py loaded without error."""
    return ns is not None


def m1():
    """Mission 1: the game runs, and the first prediction."""
    return [
        ("pygame est installé", lambda: pygame_ok and engine is not None,
         "Windows : dans Thonny, Outils › Gérer les paquets, cherche pygame-ce, Installer. "
         "Debian : appelle le professeur."),
        ("regles.py se charge sans erreur", rules_ok,
         f"regles.py ne se lance plus : {load_error}" if load_error else "regles.py est introuvable."),
        ("rapport : la vague du rançongiciel", lambda: answer(
            "vague_rancongiciel", "f5ca38f748a1d6eaf726b8a42fb575c3c71f1864a8143301782de13da2d9202b"),
         "Joue une partie, ou lis la fin de la fonction vague() ; la ligne s'écrit vague_rancongiciel=…"),
    ]


def m2():
    """Mission 2: the spam settings."""
    return [
        ("spam : 30 de vie", lambda: number("spam_vie") == 30, "Zone 1, ligne spam_vie."),
        ("spam : vitesse 130", lambda: number("spam_vitesse") == 130, "Zone 1, ligne spam_vitesse."),
        ("spam : 4 crédits de récompense", lambda: number("spam_recompense") == 4, "Zone 1, ligne spam_recompense."),
        ("rapport : tirs de firewall pour un spam", lambda: answer(
            "tirs_spam", "4e07408562bedb8b60ce05c1decfe3ad16b72230967de01f640b7e4729b49fce"),
         "Vie du spam ÷ dégâts du firewall ; la ligne s'écrit tirs_spam=…"),
    ]


def first_created(group):
    """Arguments of the first packet or defense created with creer_paquet / creer_defense."""
    created = engine._S.created[group] if engine else {}
    return next(iter(created.items()), (None, None))


def m3():
    """Mission 3: the student's defense and its upgrades."""
    def arg(key):
        value = (first_created("defense")[1] or {}).get(key)
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None

    others = ("firewall_couleur", "antivirus_couleur", "honeypot_couleur")
    return [
        ("une défense créée avec creer_defense, avec un nom",
         lambda: first_created("defense")[0] is not None and bool(str(first_created("defense")[1].get("nom") or "").strip()),
         "Zone 4 : creer_defense(\"identifiant\", nom=\"...\", ...) sans # devant."),
        ("prix de 60 crédits ou plus", lambda: (arg("prix") or 0) >= 60, "prix=... trop bas."),
        ("dégâts × cadence ne dépassent pas 30",
         lambda: arg("degats") is not None and arg("cadence") is not None and arg("degats") * arg("cadence") <= 30,
         "Calcule degats × cadence : le résultat doit rester à 30 ou moins."),
        ("portée de 180 pixels au plus", lambda: arg("portee") is not None and arg("portee") <= 180,
         "portee=... trop grande."),
        ("une couleur à elle", lambda: first_created("defense")[1].get("couleur") not in [var(o) for o in others],
         "Choisis une couleur que n'a aucune des trois défenses de départ."),
        ("deux améliorations, voies A et B, avec un nom, un prix et un bonus",
         lambda: all(upgrade(v) for v in ("A", "B")),
         "Zone 4 : creer_amelioration(\"identifiant de ta défense\", \"A\", nom=\"...\", prix=..., degats=...), "
         "puis la même chose avec \"B\"."),
        ("les deux voies améliorent des réglages différents",
         lambda: all(upgrade(v) for v in ("A", "B")) and upgrade("A") != upgrade("B"),
         "Donne à chaque voie son propre bonus : par exemple degats pour A, portee pour B."),
    ]


UPGRADE_BONUSES = ("degats", "portee", "cadence", "ralentissement", "cibles")


def upgrade(voie):
    """Bonuses (a set of names) of the upgrade of the student's defense on this path, or None."""
    ident = first_created("defense")[0]
    up = (engine._S.created["amelioration"] if engine else {}).get((ident, voie))
    if not up or not str(up.get("nom") or "").strip():
        return None
    prix = up.get("prix")
    if not isinstance(prix, (int, float)) or isinstance(prix, bool) or prix <= 0:
        return None
    bonuses = {k for k in UPGRADE_BONUSES
               if isinstance(up.get(k), (int, float)) and not isinstance(up.get(k), bool) and up.get(k) > 0}
    return frozenset(bonuses) or None


def m4():
    """Mission 4: the end-of-wave bonus (if, elif, else)."""
    full = number("vie_serveur") or 20

    def bonus(v):
        return 30 if v == full else 15 if v >= 10 else 0

    return [
        ("serveur intact : 30 crédits", lambda: ns["quand_vague_finie"](3, full) == 30,
         "if vie == vie_serveur: … dans quand_vague_finie."),
        ("10 de vie ou plus : 15 crédits",
         lambda: all(ns["quand_vague_finie"](3, v) == bonus(v) for v in (full - 1, 12, 10)),
         "elif vie >= 10: …"),
        ("moins de 10 de vie : pas de prime",
         lambda: all(ns["quand_vague_finie"](3, v) == 0 for v in (9, 5, 1)), "else: …"),
        ("if, elif et else sont utilisés",
         lambda: all(w in source("quand_vague_finie") for w in ("if ", "elif ", "else")),
         "Les trois cas s'écrivent avec if, elif et else."),
    ]


def m5():
    """Mission 5: the encrypted packet (and)."""
    def touche(defense, paquet, degats):
        return live("quand_paquet_touche", defense, paquet, degats)[0]

    return [
        ("le paquet « chiffre » est créé, nom « Paquet chiffré »",
         lambda: "chiffr" in str((engine._S.created["paquet"].get("chiffre") or {}).get("nom", "")).lower(),
         "Zone 4 : creer_paquet(\"chiffre\", nom=\"Paquet chiffré\", ...)"),
        ("le firewall ne fait rien au paquet chiffré", lambda: touche("firewall", "chiffre", 10) == 0,
         "if defense == \"firewall\" and paquet == \"chiffre\": …"),
        ("l'antivirus le touche normalement", lambda: touche("antivirus", "chiffre", 50) == 50,
         "L'antivirus garde ses dégâts contre le paquet chiffré."),
        ("les autres règles n'ont pas changé",
         lambda: touche("antivirus", "virus", 50) == 100 and touche("firewall", "virus", 10) == 5
         and touche("firewall", "spam", 10) == 10 and touche("honeypot", "ver", 2) == 2,
         "Garde les deux règles du départ (antivirus contre virus, firewall contre virus)."),
        ("un paquet chiffré à partir de la vague 6, aucun avant",
         lambda: every_wave(lambda n: (count("chiffre", plan("vague", n)[0]) >= 1) == (n >= 6)),
         "Dans vague() : if numero >= 6: envoyer(\"chiffre\")"),
    ]


def m6():
    """Mission 6: the worms of each wave (for, range)."""
    def vers(n):
        return (n - 1 if n >= 3 else 0) + (n // 2 if n >= 4 else 0)

    return [
        ("rapport : les spams de la vague 4", lambda: answer(
            "vague4_spam", "2c624232cdd221771294dfbb310aca000a0df6ac8b66b696d90ef06fdefb64a3"),
         "Compte les tours de la première boucle for quand numero vaut 4 ; la ligne s'écrit vague4_spam=…"),
        ("rapport : les vers de la vague 4", lambda: answer(
            "vague4_ver", "4e07408562bedb8b60ce05c1decfe3ad16b72230967de01f640b7e4729b49fce"),
         "range(numero - 1) quand numero vaut 4 ; la ligne s'écrit vague4_ver=…"),
        ("une salve de vers en plus à partir de la vague 4",
         lambda: every_wave(lambda n: count("ver", plan("vague", n)[0]) == vers(n)),
         "if numero >= 4: une boucle for qui envoie numero // 2 vers (range(numero // 2))."),
    ]


def m7():
    """Mission 7: the DDoS attack every 3 waves (%)."""
    def ddos(n):
        packets, messages, result = plan("quand_vague_commence", n)
        if n % 3 == 0:
            return count("spam", packets) == 10 and result == 20 and any("ddos" in m.lower() for m in messages)
        return not packets and result == 0

    return [
        ("rapport : les vagues de l'attaque", lambda: answer(
            "ddos", "376b786f9f88eb27d4888606973c7e45b719a416ac7bf3a426786ef23af1a6ca"),
         "Les numéros de 1 à 10 dont le reste de la division par 3 vaut 0 ; la ligne s'écrit ddos=…,…,…"),
        ("attaque DDoS aux vagues 3, 6, 9, 12 : 10 spams, une alerte, 20 crédits",
         lambda: every_wave(ddos, range(1, 13)),
         "Dans quand_vague_commence : if numero % 3 == 0: afficher(…), une boucle for, et return 20."),
    ]


def m8():
    """Mission 8: the attacker's budget (while)."""
    def virus(n):
        return (n * 10) // 20 if n >= 5 else 0

    return [
        ("rapport : les virus de la vague 10", lambda: answer(
            "virus_vague10", "ef2d127de37b942baad06145e54b0c619a1f22327b2ebbcfbec78f5564afe39d"),
         "Déroule la boucle à la main : budget 100, 20 par virus ; la ligne s'écrit virus_vague10=…"),
        ("vague() utilise une boucle while", lambda: "while " in source("vague"),
         "Le bloc des virus devient une boucle while."),
        ("les virus suivent le budget de l'attaquant",
         lambda: every_wave(lambda n: count("virus", plan("vague", n)[0]) == virus(n)),
         "budget = numero * 10, puis while budget >= 20: un virus, et budget = budget - 20."),
    ]


def m9():
    """Mission 9: the worm that duplicates (event)."""
    return [
        ("un ver bloqué libère un spam",
         lambda: live("quand_paquet_bloque", "ver", 8) == (8, ["spam"]),
         "Dans quand_paquet_bloque : if paquet == \"ver\": envoyer(\"spam\")."),
        ("les autres paquets ne libèrent rien",
         lambda: live("quand_paquet_bloque", "spam", 4) == (4, []) and live("quand_paquet_bloque", "virus", 10) == (10, []),
         "Seul le ver se duplique ; garde return recompense à la fin."),
    ]


def read_record():
    """Waves held in the best survival game (the record kept by the game, signed)."""
    records = engine.load_records() if engine else {}
    return max([r["vagues"] for key, r in records.items() if key.startswith("0-")] or [0])   # any level


def m10():
    """Mission 10: survival mode and its record."""
    def ransom(n):
        return (count("rancongiciel", plan("vague", n)[0]) >= 1) == (n % 5 == 0)

    return [
        ("mode survie", lambda: number("nombre_vagues") == 0, "nombre_vagues = 0"),
        ("un rançongiciel toutes les 5 vagues, et seulement celles-là",
         lambda: every_wave(ransom, range(1, 21)), "if numero % 5 == 0: …"),
        ("record : 5 vagues tenues ou plus", lambda: read_record() >= 5,
         "Joue en mode survie : le record s'enregistre quand le serveur tombe."),
    ]


MISSIONS = [
    ("prise de poste", m1), ("les spams ont muté", m2), ("ta propre défense", m3),
    ("la prime de fin de vague", m4), ("le paquet chiffré", m5), ("nouvelle vague de vers", m6),
    ("attaque DDoS", m7), ("le budget de l'attaquant", m8), ("le ver qui se duplique", m9),
    ("le défi survie", m10),
]


# --- Git: the commits of a workshop ---------------------------------------------------
TITLES = {
    "ap08": ["ap08-00 : code de depart", "ap08-01 : prise de poste", "ap08-02 : les spams ont mute",
             "ap08-03a : ma defense", "ap08-03b : ses ameliorations", "ap08-04 : la prime",
             "ap08-fin : fin de seance"],
    "ap09": ["ap09-00 : reprise", "ap09-05 : le paquet chiffre", "ap09-06 : les vers",
             "ap09-07 : attaque ddos", "ap09-08 : le budget", "ap09-09 : le ver",
             "ap09-10a : mode survie", "ap09-10b : mes regles", "ap09-fin : fin de seance"],
}
PARTS = {"ap08": range(1, 5), "ap09": range(5, 11)}


def git(*args):
    """Output of a git command in the game folder ("" if it fails or git is missing)."""
    try:
        done = subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def git_checks(part):
    """The repository and the commits of ap08 or ap09."""
    titles = set(git("log", "--format=%s").splitlines())
    missing = [t for t in TITLES[part] if t not in titles]
    remote = git("remote", "get-url", "origin")
    ssh = remote.startswith(("git@github.com:", "ssh://git@ssh.github.com", "ssh://git@github.com"))
    sent = git("rev-parse", "@{u}")
    how_many = {"ap08": "sept", "ap09": "neuf"}[part]
    return [
        ("dépôt en SSH, branche main", lambda: ssh and git("branch", "--show-current") == "main",
         "L'adresse de ton dépôt commence par git@github.com: ; vérifie avec git remote -v et git status."),
        (f"les {how_many} commits de l'{part}", lambda: not missing,
         "Titres absents ou différents : " + " | ".join(missing)),
        ("tout est envoyé sur GitHub",
         lambda: bool(sent) and sent == git("rev-parse", "HEAD") and not git("status", "--porcelain"),
         "git status : il reste quelque chose à enregistrer (add, commit) ou à envoyer (push)."),
    ]


def run_checks(checks):
    """Runs and prints a list of checks: score, total."""
    score = 0
    for label, test, hint in checks:
        if test():
            score += 1
            print(f"  {G}✓{N} {label}")
        else:
            print(f"  {R}✗{N} {label}")
            print(f"    {D}→ {hint}{N}")
    return score, len(checks)


def run(number_):
    """Runs the checks of one mission and prints them."""
    title, build = MISSIONS[number_ - 1]
    print(f"\n{B}Mission {number_} : {title}{N}")
    checks = build()
    if not rules_ok() and number_ != 1:
        print(f"  {R}✗{N} regles.py ne se lance plus")
        print(f"    {D}→ {load_error}{N}")
        return 0, len(checks)
    score = total = 0
    for label, test, hint in checks:
        total += 1
        try:
            ok = bool(test())
        except Exception as exc:  # noqa: BLE001 - a student error fails the check
            ok = False
            hint = f"{hint} (erreur : {type(exc).__name__} : {exc})"
        if ok:
            score += 1
            print(f"  {G}✓{N} {label}")
        else:
            print(f"  {R}✗{N} {label}")
            print(f"    {D}→ {hint}{N}")
    return score, total


def main():
    """Asks for the mission (or takes it from the command line) and checks."""
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    if arg is None:
        try:
            arg = input("Numéro de la mission, ap08 ou ap09 (Entrée = toutes) : ").strip().lower()
        except EOFError:
            arg = ""
    print(f"\n{B}[ ap08 et ap09 : Cyber Tower Defense ]{N}")
    if arg.isdigit() and 1 <= int(arg) <= len(MISSIONS):
        n = int(arg)
        score, total = run(n)
        print()
        if score == total:
            print(f"  {B}Bilan {score}/{total}{N} : mission {n} validée, passe à la suivante")
            return 0
        print(f"  {B}Bilan {score}/{total}{N} : corrige les ✗, enregistre regles.py (Ctrl+S), puis relance check.py")
        return 1
    score = total = 0
    part = arg if arg in PARTS else None
    if part:
        print(f"\n{B}Git : {part}{N}")
        score, total = run_checks(git_checks(part))
    for n in PARTS[part] if part else range(1, len(MISSIONS) + 1):
        s, t = run(n)
        score, total = score + s, total + t
    print()
    if score == total:
        what = f"{part} validée" if part else "toutes les missions sont validées"
        print(f"  {B}Bilan {score}/{total}{N} : {what}, appelle le professeur")
        return 0
    print(f"  {B}Bilan {score}/{total}{N} : corrige les ✗, enregistre regles.py (Ctrl+S), puis relance check.py")
    return 1


if __name__ == "__main__":
    sys.exit(main())
