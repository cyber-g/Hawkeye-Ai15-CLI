"""Medias de la camera : selection par periode, tableau lisible, telechargement, suppression."""
import datetime as D
import os
import re
import sys
import time
from email.utils import parsedate_to_datetime

from .api import ApiError, ok

KNOWN = ("NAME", "TIME", "SIZE", "MIME", "URL", "FPATH")


def human_size(n):
    for unit in ("o", "Ko", "Mo", "Go"):
        if n < 1024 or unit == "Go":
            return f"{n:.0f} {unit}" if unit == "o" else f"{n:.1f} {unit}"
        n /= 1024


def size_of(f):
    try:
        return int(f.get("SIZE") or 0)
    except (TypeError, ValueError):
        return 0


def utc_time(t):
    try:
        return parsedate_to_datetime(t).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return t or ""


def file_date(f):
    """Date du nom de fichier AAAAMMJJ_... (heure camera), a defaut celle du champ TIME."""
    m = re.match(r"(\d{8})_", f.get("NAME", ""))
    try:
        if m:
            return D.datetime.strptime(m.group(1), "%Y%m%d").date()
        return parsedate_to_datetime(f.get("TIME", "")).date()
    except Exception:
        return None


def period_range(p, today=None):
    """Bornes (incluses) d'une periode : all, today, week, 7d, AAAA-MM-JJ..AAAA-MM-JJ, etc."""
    t = today or D.date.today()
    d1 = D.timedelta(days=1)
    wk = t - t.weekday() * d1                                   # lundi courant
    pm = t.replace(day=1) - d1                                  # fin du mois precedent
    nm = (t.replace(day=28) + 4 * d1).replace(day=1)            # debut du mois suivant
    fixed = {
        "all": (D.date.min, D.date.max),
        "today": (t, t), "yesterday": (t - d1, t - d1),
        "week": (wk, wk + 6 * d1), "last-week": (wk - 7 * d1, wk - d1),
        "month": (t.replace(day=1), nm - d1), "last-month": (pm.replace(day=1), pm),
        "year": (D.date(t.year, 1, 1), D.date(t.year, 12, 31)),
        "last-year": (D.date(t.year - 1, 1, 1), D.date(t.year - 1, 12, 31)),
    }
    if p in fixed:
        return fixed[p]
    m = re.fullmatch(r"(\d+)d", p)
    if m:
        return t - (int(m.group(1)) - 1) * d1, t
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)(?:\.\.(\d{4}-\d\d-\d\d))?", p)
    if m:
        return D.date.fromisoformat(m.group(1)), D.date.fromisoformat(m.group(2) or m.group(1))
    raise ValueError(f"periode inconnue: {p} (voir --help)")


def select(files, period):
    lo, hi = period_range(period)
    return [f for f in files if file_date(f) and lo <= file_date(f) <= hi]


def rel_path(f):
    """Chemin local relatif (record/x.mp4) ; None s'il tente de sortir du dossier."""
    rel = (f.get("FPATH") or f.get("NAME", "")).lstrip("/")
    return None if not rel or ".." in rel.split("/") else rel


def format_table(resp):
    """Liste exhaustive des medias, groupee par dossier et alignee en colonnes."""
    files = resp.get("data") or []

    def row(f):
        extra = " ".join(f"{k}={v}" for k, v in f.items() if k not in KNOWN)
        return (f.get("NAME", ""), utc_time(f.get("TIME", "")), human_size(size_of(f)),
                str(f.get("SIZE", "")), f.get("MIME", ""),
                f.get("URL", "") + ("  " + extra if extra else ""))

    groups = {}
    for f in files:
        groups.setdefault(os.path.dirname(f.get("FPATH", "")) or "?", []).append(f)
    hdr = ("NOM", "DATE (UTC)", "TAILLE", "OCTETS", "MIME", "URL")
    rows = {g: [row(f) for f in fs] for g, fs in groups.items()}
    w = [max([len(hdr[i])] + [len(x[i]) for rs in rows.values() for x in rs]) for i in range(5)]

    def line(x):
        return "  " + "  ".join([x[0].ljust(w[0]), x[1].ljust(w[1]), x[2].rjust(w[2]),
                                 x[3].rjust(w[3]), x[4].ljust(w[4]), x[5]])

    meta = " ".join(f"{k}={v}" for k, v in resp.items() if k != "data")
    out = [f"Reponse: {meta} | {len(files)} fichiers, {human_size(sum(map(size_of, files)))}"]
    for g, fs in groups.items():
        out += ["", f"{g}  ({len(fs)} fichiers, {human_size(sum(map(size_of, fs)))})", line(hdr)]
        out += [line(x) for x in rows[g]]
    return "\n".join(out)


def _progress(done, total):
    pct = f"{100 * done // total:3d}% " if total else ""
    sys.stderr.write(f"\r    {pct}{human_size(done)}    ")
    sys.stderr.flush()


def download(cam, files, dest):
    """Telecharge en conservant record/ et snap/ ; ignore les fichiers deja presents."""
    tty = sys.stderr.isatty()
    n, done, skip, fail = len(files), 0, 0, 0
    for i, f in enumerate(files, 1):
        rel = rel_path(f)
        if not rel:
            print(f"[{i}/{n}] chemin refuse: {f.get('FPATH')}", file=sys.stderr)
            fail += 1
            continue
        out = os.path.join(dest, rel)
        if os.path.isfile(out) and str(os.path.getsize(out)) == str(f.get("SIZE")):
            print(f"[{i}/{n}] deja present: {rel}")
            skip += 1
            continue
        print(f"[{i}/{n}] {rel}", flush=True)
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        try:
            cam.fetch(f.get("URL") or cam.base + "/" + rel, out, _progress if tty else None)
            done += 1
        except ApiError as e:
            print(f"  ECHEC: {e}", file=sys.stderr)
            fail += 1
        finally:
            if tty:
                sys.stderr.write("\n")
    print(f"Termine: {done} telecharges, {skip} deja presents, {fail} echecs -> {dest}/")
    return fail == 0


def delete(cam, fpaths):
    done, fail = 0, 0
    for p in fpaths:
        r = cam.delete(p)
        if ok(r):
            done += 1
        else:
            print(f"  ECHEC {p}: {r}", file=sys.stderr)
            fail += 1
    print(f"Termine: {done} supprimes, {fail} echecs")
    return fail == 0


def snap_here(cam, out=None, wait=10):
    """Prend une photo, attend son apparition dans la liste, la telecharge ici."""
    before = {f.get("FPATH") for f in cam.files()}
    r = cam.snapshot()
    if not ok(r):
        raise ApiError(f"echec snapshot: {r}")
    for _ in range(wait):
        time.sleep(1)
        new = [f for f in cam.files()
               if f.get("FPATH", "").startswith("/snap/") and f.get("FPATH") not in before]
        if new:
            f = new[-1]
            dest = out or f.get("NAME") or os.path.basename(f["FPATH"])
            cam.fetch(f.get("URL") or cam.base + f["FPATH"], dest)
            return dest
    raise ApiError("photo prise mais introuvable dans la liste")
