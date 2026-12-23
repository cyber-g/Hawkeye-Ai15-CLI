# Hawkeye-Ai15-CLI

Unofficial Python CLI for the **GTGUARD Hawkeye Ai15** thermal monocular over Wi-Fi: live RTSP view and recording, image settings, remote snapshots, media listing, download by period and deletion. Standard library only.

> Independent project, not affiliated with or endorsed by GTGUARD. Product names are trademarks of their respective owners.

## Features

- **Live video**: low-latency viewing (`ffplay`), stream analysis (`ffprobe`), local recording without re-encoding (`ffmpeg`).
- **Settings**: digital zoom, false-colour palette, scene mode, brightness / contrast / sharpness, fusion mode.
- **Remote snapshot**: take a photo on the camera, optionally downloading it to the current folder in one step.
- **Media management**: readable listing grouped by folder, download by period (today, week, month, date ranges…) with resume, deletion with confirmation.
- **Raw access**: send any GET / POST request to the camera API for exploration.
- **Reusable library**: the `hawkeye_ai15.api.Camera` class wraps the whole protocol.

## Requirements

- Python 3.7 or later. The code uses the standard library only.
- [FFmpeg](https://ffmpeg.org/) (`ffplay`, `ffprobe`, `ffmpeg`) for the `stream`, `probe` and `rec` commands.
- A computer connected to the camera's Wi-Fi network.

## Installation

```bash
git clone https://github.com/cyber-g/Hawkeye-Ai15-CLI.git
cd Hawkeye-Ai15-CLI
./hawkeye.py --help
```

To call it from any folder, link the entry script into your `PATH`:

```bash
ln -s "$PWD/hawkeye.py" ~/.local/bin/hawkeye
```

## Connecting to the camera

1. On the camera, long-press the menu button and enable the **AP** option.
2. Connect the computer to the Wi-Fi network `Hawkeye AP-<last 6 digits of the serial number>`, using the factory password `12345678` printed in the user manual.
3. The camera answers at `192.168.0.1`.

The camera also offers a Wi-Fi client mode, where it joins a hotspot or router named `Hawkeye-WIFI` (described in the user manual and untested with this tool). In that case, pass the address it receives with `--ip` or the `HAWKEYE_IP` environment variable:

```bash
./hawkeye.py --ip 192.168.1.42 status
HAWKEYE_IP=192.168.1.42 ./hawkeye.py files
```

## Usage

```
./hawkeye.py [--ip IP] <command> [arguments]
./hawkeye.py <command> --help
```

The program prints its messages in French.

### Video

| Command | Action |
|---|---|
| `stream` | Display the live stream with low latency (ffplay) |
| `probe` | Show the stream codec, resolution and frame rate (ffprobe) |
| `rec [file.mp4]` | Record the stream locally without re-encoding; Ctrl-C stops (default name `hawkeye_<date>.mp4`) |

### Status

| Command | Action |
|---|---|
| `status` | Read every setting at once |
| `get-zoom`, `get-palette`, `get-image`, `get-scene`, `get-fusion` | Read one setting |

### Settings and capture

| Command | Action |
|---|---|
| `zoom <1\|2\|4\|8>` | Digital zoom |
| `palette <n>` | False-colour palette (see [Palettes](#palettes-and-scenes)) |
| `scene <n>` | Scene mode, 0 to 9 |
| `image [bri] [con] [sha]` | Brightness, contrast, sharpness, 0 to 100 (default 50 each) |
| `fusion [true\|false] [mode] [type]` | Fusion mode (default `false 0 0`) |
| `snap` | Take a photo, stored on the camera under `/snap/` |
| `snap-here [file.jpg]` | Take a photo and download it to the current folder |

### Media

| Command | Action |
|---|---|
| `files [--json]` | List all media, grouped by folder, with name, UTC date, size, exact byte count, MIME type and URL; `--json` prints the raw camera answer |
| `get-file <path> [dest]` | Download one file, e.g. `get-file snap/20261223_184605.jpg` |
| `download <period> [folder]` | Download the media of a period into `folder` (default `hawkeye_media`), keeping the `record/` and `snap/` sub-folders; files already present with the same size are skipped |
| `delete <period\|/path>... [-y]` | Delete media on the camera; lists the files, then asks for confirmation (`-y` skips it) |

### Raw requests

| Command | Action |
|---|---|
| `raw-get <endpoint>` | e.g. `raw-get system/getZoom` |
| `raw-post <endpoint> ['<json>']` | e.g. `raw-post system/setZoom '{"enable":true,"factor":2}'` |

### Periods

Used by `download` and `delete`. A file's date comes from its name (`YYYYMMDD_HHMMSS`, camera clock), and from the `TIME` field when the name carries no date.

| Period | Files selected |
|---|---|
| `all` | every file |
| `today`, `yesterday` | one day |
| `week`, `last-week` | current / previous week, Monday to Sunday |
| `month`, `last-month` | current / previous calendar month |
| `year`, `last-year` | current / previous calendar year |
| `7d` (any `<N>d`) | the last N days, today included |
| `2026-12-23` | one given day |
| `2026-11-18..2026-11-21` | a date range, both ends included |

### Examples

```bash
./hawkeye.py status
./hawkeye.py zoom 2
./hawkeye.py palette 2                  # white-hot
./hawkeye.py snap-here deer.jpg
./hawkeye.py rec night_walk.mp4
./hawkeye.py files
./hawkeye.py download week ~/Pictures/thermal
./hawkeye.py delete last-month          # lists, then asks for confirmation
./hawkeye.py delete /snap/20261223_184605.jpg /snap/20261223_184111.jpg -y
```

### Palettes and scenes

Palette values observed on the stream (the camera menu shows five names: White / Black / Red / Green / Iron hot):

| Value | Look |
|---|---|
| 2 | white-hot |
| 0, 1 | black-hot (grey) |
| 11 | green |
| 3, 17 | ironbow (blue > green > yellow) |
| 18 | gold |
| 5, 15 | magenta |
| 4, 16 | blue |
| 7 | cyan |
| 9 | brown / sepia |
| 14 | blue-violet (default) |

The camera accepts scene modes 0 to 9; modes 1 and 7 saturate the image. The six menu presets (Normal, Outline, City, Forest, Rainforest, Birdwatching) differ visibly only on scenes with relief: select one with the camera button and read it back with `get-scene` to map the values.

## Use as a library

```python
from hawkeye_ai15.api import Camera, ok

cam = Camera("192.168.0.1")
print(cam.get("getZoom"))
if ok(cam.snapshot()):
    for f in cam.files():
        print(f["FPATH"], f["SIZE"])
cam.delete("/snap/20261223_184605.jpg")
```

## Camera protocol

Reconstructed from the official GTshare app (v2.1.3) and tests on the device. The camera runs embedded Linux on an Artosyn SoC.

| Service | Address |
|---|---|
| RTSP video | `rtsp://192.168.0.1:554/ch0/stream0` (H.264, 512x384, 25 fps) |
| REST API | `http://192.168.0.1:8080/api/v1/` (no authentication) |
| Media files | `http://192.168.0.1:8080/<FPATH>`, also served under `/mnt/<FPATH>` |

| Endpoint | Method | Body / parameters |
|---|---|---|
| `system/getZoom`, `getPseudoColor`, `getIRImageParam`, `getIRImageSence`, `getFusionMode` | GET | none; answer `{"status":0,"data":{...}}` |
| `system/setZoom` | POST | `{"enable":true,"factor":2}` |
| `system/setPseudoColor` | POST | `{"enable":true,"mode":14}` |
| `system/setIRImageSence` | POST | `{"mode":6}` |
| `system/setIRImageParam` | POST | `{"brightness":50,"contrast":50,"sharpness":50}` |
| `system/setFusionMode` | POST | `{"enable":false,"mode":0,"type":0}` |
| `system/snapshot` | POST | `{"count":1}` |
| `file/list` | GET | none; `data` lists `NAME`, `URL`, `FPATH`, `MIME`, `SIZE` (bytes), `TIME` (UTC) |
| `file/delete` | DELETE | query string `?path=<FPATH>`, e.g. `?path=/snap/20261223_184605.jpg` |

Observed behaviour:

- A successful request answers `"status":0` and `"detail":"ok"`.
- `system/*` endpoints read a JSON body whatever the HTTP method. They ignore unknown fields and answer `"error:Invalid request field"` when a required field is missing.
- A query string on a `system/*` endpoint makes the router answer `"unknown url"`.
- `file/delete` reads its target from the `path` query parameter and answers `405 InvalidRequestField` to the other forms tested (JSON body, POST, PUT, other parameter names).
- The app also references `system/vrecord` (video recording) and `system/upgradeImage` (firmware update); their request formats remain undocumented.

## Notes and limitations

- **Time zones**: file names carry the camera's local time (observed UTC+8), while `TIME` and the `files` listing show UTC. Periods follow the computer's date, so a late-evening file can belong to the next day.
- **Snapshots**: names have a one-second resolution; two photos taken within the same second share a name, and `snap-here` then reports the photo as missing from the list. `{"count":3}` produced a single photo during tests.
- **Deletion is permanent**: back up first with `download all`.
- **Security**: the camera API has no authentication, so any device on its Wi-Fi network can change settings and delete media.

## Project layout

```
hawkeye.py            entry script (project header)
hawkeye_ai15/
  __init__.py         version and project URL
  api.py              camera protocol: REST client, RTSP address, file transfer
  media.py            periods, listing table, download, delete, snap-here
  cli.py              argparse sub-commands and help
```

## License

[GNU General Public License v3.0](LICENSE).
