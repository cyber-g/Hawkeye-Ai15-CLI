"""Protocole de la camera : API REST HTTP (port 8080, sans authentification) et flux RTSP.

Conventions observees sur l'appareil :
  system/get*            GET, reponse {"status": 0, "data": {...}}
  system/set*, snapshot  POST + corps JSON ; champ requis absent -> "Invalid request field",
                         champs inconnus ignores, parametres d'URL refuses ("unknown url")
  file/list              GET, medias : NAME, URL, FPATH, MIME, SIZE (octets), TIME (UTC)
  file/delete            DELETE ?path=<FPATH>
  medias                 http://IP:8080/<FPATH>  (aussi servis sous /mnt/<FPATH>)
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_IP = "192.168.0.1"
TIMEOUT = 6
GETTERS = {"zoom": "getZoom", "palette": "getPseudoColor", "image": "getIRImageParam",
           "scene": "getIRImageSence", "fusion": "getFusionMode"}


class ApiError(Exception):
    """Camera injoignable, reponse illisible ou transfert interrompu."""


def ok(resp):
    """Vrai si la camera a accepte la commande (status 0)."""
    return isinstance(resp, dict) and resp.get("status") == 0


class Camera:
    def __init__(self, ip=DEFAULT_IP, timeout=TIMEOUT):
        self.ip, self.timeout = ip, timeout
        self.base = f"http://{ip}:8080"
        self.rtsp = f"rtsp://{ip}:554/ch0/stream0"

    def request(self, method, endpoint, body=None, query=None):
        """Appel generique de http://IP:8080/api/v1/<endpoint> ; renvoie le JSON decode."""
        url = f"{self.base}/api/v1/{endpoint}"
        if query:
            url += "?" + urllib.parse.urlencode(query, safe="/")
        data = None if body is None else json.dumps(body).encode()
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
        except (urllib.error.URLError, OSError) as e:
            raise ApiError(f"camera injoignable ({self.ip}): {e}") from e
        try:
            return json.loads(raw)
        except ValueError:
            raise ApiError(f"reponse illisible de {endpoint}: {raw[:120]!r}") from None

    def get(self, name):
        return self.request("GET", "system/" + name)

    def post(self, name, body):
        return self.request("POST", "system/" + name, body)

    # --- reglages -----------------------------------------------------------
    def zoom(self, factor):
        return self.post("setZoom", {"enable": True, "factor": factor})

    def palette(self, mode):
        return self.post("setPseudoColor", {"enable": True, "mode": mode})

    def scene(self, mode):
        return self.post("setIRImageSence", {"mode": mode})

    def image(self, brightness=50, contrast=50, sharpness=50):
        return self.post("setIRImageParam", {"brightness": brightness, "contrast": contrast,
                                             "sharpness": sharpness})

    def fusion(self, enable=False, mode=0, kind=0):
        return self.post("setFusionMode", {"enable": enable, "mode": mode, "type": kind})

    def snapshot(self):
        return self.post("snapshot", {"count": 1})

    # --- medias -------------------------------------------------------------
    def file_list(self):
        """Reponse complete de file/list (command, status, datail, data)."""
        return self.request("GET", "file/list")

    def files(self):
        return self.file_list().get("data") or []

    def delete(self, fpath):
        return self.request("DELETE", "file/delete", query={"path": fpath})

    def fetch(self, url, dest, progress=None, chunk=1 << 16):
        """Telecharge url vers dest via dest.part ; progress(octets_recus, total)."""
        tmp = dest + ".part"
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as r, open(tmp, "wb") as out:
                total, done = int(r.headers.get("Content-Length") or 0), 0
                for block in iter(lambda: r.read(chunk), b""):
                    out.write(block)
                    done += len(block)
                    if progress:
                        progress(done, total)
            os.replace(tmp, dest)
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ApiError(f"echec telechargement {url}: {e}") from e
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
