"""Interface en ligne de commande : une sous-commande argparse par action."""
import argparse
import json
import os
import shutil
import sys
import time

from . import __url__, __version__, media
from .api import DEFAULT_IP, GETTERS, ApiError, Camera, ok

NOTES = """\
periodes (download, delete) :
  all | today | yesterday | week | last-week | month | last-month | year | last-year
  <N>d (N derniers jours, ex 7d) | AAAA-MM-JJ | AAAA-MM-JJ..AAAA-MM-JJ
  Date = celle du nom de fichier (heure camera). Semaine = lundi-dimanche.

palettes 'palette <n>' (colormaps internes, aspect observe sur le flux) :
  2=blanc-chaud  0/1=noir-chaud(gris)  11=vert  3/17=ironbow(bleu>vert>jaune)
  18=or  5/15=magenta  4/16=bleu  7=cyan  9=brun/sepia  14=bleu-violet(defaut)
  (le menu de la camera n'expose que 5 noms : White/Black/Red/Green/Iron hot)

scenes 'scene <n>' : 0-9 acceptes ; eviter 1 et 7 (saturent). Les 6 presets du menu
  (Normal/Outline/City/Forest/Rainforest/Birdwatching) ne se distinguent que sur
  une scene avec du relief ; confirmer par bouton camera + 'get-scene'.
"""


def show(resp):
    """Affiche la reponse JSON ; code de sortie 0 si la camera a accepte."""
    print(json.dumps(resp, indent=2, ensure_ascii=False))
    return 0 if ok(resp) else 1


def _exec(argv):
    if not shutil.which(argv[0]):
        raise ApiError(f"{argv[0]} introuvable (installer ffmpeg)")
    os.execvp(argv[0], argv)


# --- video --------------------------------------------------------------------
def cmd_stream(cam, a):
    _exec(["ffplay", "-hide_banner", "-loglevel", "warning", "-fflags", "nobuffer",
           "-flags", "low_delay", "-framedrop", "-rtsp_transport", "tcp", cam.rtsp])


def cmd_probe(cam, a):
    _exec(["ffprobe", "-hide_banner", "-rtsp_transport", "tcp", "-i", cam.rtsp])


def cmd_rec(cam, a):
    out = a.file or time.strftime("hawkeye_%Y%m%d_%H%M%S.mp4")
    print(f"Enregistrement vers {out} (Ctrl-C pour arreter)", flush=True)
    _exec(["ffmpeg", "-rtsp_transport", "tcp", "-i", cam.rtsp, "-c", "copy", out])


# --- etat -----------------------------------------------------------------------
def cmd_status(cam, a):
    for name in GETTERS.values():
        print("#", name)
        show(cam.get(name))


def cmd_get(cam, a):
    return show(cam.get(a.getter))


# --- fichiers -------------------------------------------------------------------
def cmd_files(cam, a):
    resp = cam.file_list()
    print(json.dumps(resp, ensure_ascii=False) if a.json else media.format_table(resp))


def cmd_get_file(cam, a):
    dest = a.dest or os.path.basename(a.path)
    cam.fetch(f"{cam.base}/mnt/{a.path.lstrip('/')}", dest)
    print("->", dest)


def cmd_snap_here(cam, a):
    print("->", media.snap_here(cam, a.file))


def cmd_download(cam, a):
    files = media.select(cam.files(), a.period)
    if not files:
        print(f"Aucun fichier pour '{a.period}'")
        return 0
    return 0 if media.download(cam, files, a.dest) else 1


def cmd_delete(cam, a):
    files = cam.files() if any(not t.startswith("/") for t in a.targets) else []
    paths = []
    for t in a.targets:
        sel = [t] if t.startswith("/") else [f.get("FPATH") for f in media.select(files, t)]
        paths += [p for p in sel if p and p not in paths]
    if not paths:
        print("Aucun fichier pour: " + " ".join(a.targets))
        return 0
    for p in paths:
        print("  " + p)
    if not a.yes:
        try:
            rep = input(f"Supprimer ces {len(paths)} fichiers de la camera (irreversible) ? [o/N] ")
        except EOFError:
            rep = ""
        if not rep.strip().lower().startswith(("o", "y")):
            print("Annule")
            return 0
    return 0 if media.delete(cam, paths) else 1


# --- analyseur ------------------------------------------------------------------
def build_parser():
    p = argparse.ArgumentParser(
        prog="hawkeye.py", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=NOTES,
        description="Client Wi-Fi non officiel du monoculaire thermique GTGUARD Hawkeye Ai15.")
    p.add_argument("--ip", default=os.environ.get("HAWKEYE_IP", DEFAULT_IP),
                   help=f"adresse de la camera (defaut: $HAWKEYE_IP ou {DEFAULT_IP})")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__} - {__url__}")
    sub = p.add_subparsers(metavar="<commande>")

    def cmd(name, fn, text, **defaults):
        c = sub.add_parser(name, help=text, description=text)
        c.set_defaults(fn=fn, **defaults)
        return c

    # video
    cmd("stream", cmd_stream, "afficher le flux (ffplay, faible latence)")
    cmd("probe", cmd_probe, "analyser le flux (ffprobe : codec, resolution)")
    cmd("rec", cmd_rec, "enregistrer le flux en local (remux, sans reencodage)").add_argument(
        "file", nargs="?", help="fichier .mp4 (defaut: hawkeye_<date>.mp4)")
    # etat
    cmd("status", cmd_status, "lire tous les parametres")
    for key, getter in GETTERS.items():
        cmd("get-" + key, cmd_get, f"lire le parametre {key} ({getter})", getter=getter)
    # controle
    cmd("zoom", lambda cam, a: show(cam.zoom(a.factor)), "zoom numerique").add_argument(
        "factor", type=int, choices=(1, 2, 4, 8))
    cmd("palette", lambda cam, a: show(cam.palette(a.mode)),
        "palette pseudo-couleur (voir liste en bas de l'aide generale)").add_argument("mode", type=int)
    cmd("scene", lambda cam, a: show(cam.scene(a.mode)), "mode de scene (0-9)").add_argument(
        "mode", type=int)
    c = cmd("image", lambda cam, a: show(cam.image(a.brightness, a.contrast, a.sharpness)),
            "luminosite, contraste, nettete (0-100, defaut 50)")
    for name in ("brightness", "contrast", "sharpness"):
        c.add_argument(name, type=int, nargs="?", default=50)
    c = cmd("fusion", lambda cam, a: show(cam.fusion(a.enable == "true", a.mode, a.type)),
            "mode de fusion")
    c.add_argument("enable", nargs="?", default="false", choices=("true", "false"))
    c.add_argument("mode", type=int, nargs="?", default=0)
    c.add_argument("type", type=int, nargs="?", default=0)
    cmd("snap", lambda cam, a: show(cam.snapshot()),
        "prendre une photo (stockee sur la camera dans /snap/)")
    cmd("snap-here", cmd_snap_here,
        "prendre une photo et la telecharger dans le dossier courant").add_argument(
        "file", nargs="?", help="nom local (defaut: nom donne par la camera)")
    # fichiers
    cmd("files", cmd_files, "lister les medias (tableau par dossier)").add_argument(
        "--json", action="store_true", help="reponse brute de la camera")
    c = cmd("get-file", cmd_get_file, "telecharger un media (http://IP:8080/mnt/<chemin>)")
    c.add_argument("path", help="chemin du media, ex snap/20261223_184605.jpg")
    c.add_argument("dest", nargs="?", help="fichier local (defaut: nom du media)")
    c = cmd("download", cmd_download, "telecharger les medias d'une periode (record/ et snap/ "
            "conserves, fichiers deja presents ignores)")
    c.add_argument("period", help="periode (voir liste en bas de l'aide generale)")
    c.add_argument("dest", nargs="?", default="hawkeye_media", help="dossier (defaut: hawkeye_media)")
    c = cmd("delete", cmd_delete, "supprimer des medias sur la camera (liste puis confirmation)")
    c.add_argument("targets", nargs="+", metavar="periode|/chemin",
                   help="periode ou chemin(s), ex /snap/20261223_184605.jpg")
    c.add_argument("-y", "--yes", action="store_true", help="sans confirmation")
    # brut
    cmd("raw-get", lambda cam, a: show(cam.request("GET", a.endpoint)),
        "GET brut, ex: raw-get system/getZoom").add_argument("endpoint")
    c = cmd("raw-post", lambda cam, a: show(cam.request("POST", a.endpoint, json.loads(a.body))),
            "POST brut, ex: raw-post system/setZoom '{\"enable\":true,\"factor\":2}'")
    c.add_argument("endpoint")
    c.add_argument("body", nargs="?", default="{}")
    cmd("help", lambda cam, a: p.print_help(), "afficher cette aide")
    return p


def main(argv=None):
    parser = build_parser()
    a = parser.parse_args(argv)
    if not hasattr(a, "fn"):
        parser.print_help()
        return 0
    try:
        return a.fn(Camera(a.ip), a) or 0
    except (ApiError, ValueError) as e:
        print("erreur:", e, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(file=sys.stderr)
        return 130
