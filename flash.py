#!/usr/bin/env python3
"""Compile le firmware Vial du Dactyl Pico avec la keymap du site, puis le flashe.

    python3 flash.py                         keymap de firmware/source/keymaps/vial/keymap.c
                                             (celle que le site écrit avec « Enregistrer »)
    python3 flash.py ~/Téléchargements/keymap.c    keymap téléchargée depuis le site
    python3 flash.py --no-flash              compile seulement (firmware/*.uf2)

Étapes :
  1. récupère vial-qmk dans ./vial-qmk la première fois (long : ~1 Go avec les sous-modules) ;
  2. copie firmware/source (+ la keymap) dans vial-qmk/keyboards/handwired/dactyl_pico ;
  3. compile avec arm-none-eabi-gcc s'il est installé, sinon avec Docker/Podman ;
  4. passe le Pico en bootloader par USB (commande ajoutée dans firmware/source/dactyl_pico.c),
     copie le .uf2 sur le disque RPI-RP2, puis recharge la keymap de keymap.c dans la mémoire
     du clavier (sinon Vial peut garder l'ancienne).

La toute première fois, le firmware déjà flashé ne connaît pas la commande de l'étape 4 :
le programme demande alors d'appuyer une seule fois sur Fn + Échap (ou BOOTSEL / double RESET).
Le passage en bootloader et le rechargement de la keymap par USB ne marchent que sous Linux.
"""
import argparse
import os
import pathlib
import select
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
SOURCE = HERE / "firmware" / "source"
OUT_DIR = HERE / "firmware"
QMK_DEFAULT = HERE / "vial-qmk"
QMK_REPO = "https://github.com/vial-kb/vial-qmk"
KEYBOARD = "handwired/dactyl_pico"
VID, PID = 0xFEED, 0x4450              # firmware/source/keyboard.json
RAW_USAGE_PAGE = b"\x06\x60\xff"       # usage page 0xFF60 dans le descripteur HID
RAW_SIZE = 32
CMD_BOOTLOADER = bytes([0xD0]) + b"BOOT"
CMD_KEYMAP_RESET = bytes([0x06])       # VIA id_dynamic_keymap_reset : EEPROM <- keymap.c
UDEV_HINT = (
    "Accès refusé à /dev/hidraw*. Ajoute une règle udev (une seule fois) :\n"
    '  echo \'KERNEL=="hidraw*", SUBSYSTEM=="hidraw", ATTRS{idVendor}=="feed", '
    'ATTRS{idProduct}=="4450", MODE="0660", TAG+="uaccess"\' '
    "| sudo tee /etc/udev/rules.d/59-dactyl-pico.rules\n"
    "  sudo udevadm control --reload && sudo udevadm trigger\n"
    "puis débranche / rebranche le clavier."
)


def say(msg):
    print(f"==> {msg}", flush=True)


def die(msg):
    print(f"Erreur : {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd, cwd, env=None):
    print("    $ " + " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run(cmd, cwd=cwd, env=env)
    if r.returncode:
        die(f"la commande a échoué (code {r.returncode})")


# --------------------------------------------------------------------------- compilation

def ensure_tree(qmk):
    if (qmk / "Makefile").is_file():
        return
    if not shutil.which("git"):
        die("git est nécessaire pour récupérer vial-qmk")
    say(f"Téléchargement de vial-qmk dans {qmk} (première fois seulement)")
    run(["git", "clone", "--depth", "1", QMK_REPO, str(qmk)], HERE)
    run(["git", "submodule", "update", "--init", "--recursive", "--depth", "1"], qmk)


def sync_keyboard(qmk, keymap_name, keymap_file):
    dest = qmk / "keyboards" / KEYBOARD
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(SOURCE, dest)
    target = dest / "keymaps" / keymap_name / "keymap.c"
    if not target.parent.is_dir():
        die(f"keymap « {keymap_name} » absente de {SOURCE / 'keymaps'}")
    if keymap_file:
        shutil.copyfile(keymap_file, target)
    say(f"Keymap utilisée : {keymap_file or SOURCE / 'keymaps' / keymap_name / 'keymap.c'}")


def build(qmk, keymap_name, engine):
    target = f"{KEYBOARD}:{keymap_name}"
    # la compilation QMK appelle aussi la CLI Python « qmk » (pip install qmk)
    local = all(shutil.which(t) for t in ("make", "arm-none-eabi-gcc", "qmk"))
    if engine == "local" or (engine == "auto" and local):
        if not local:
            die("make, arm-none-eabi-gcc et qmk (pip install qmk) sont nécessaires pour compiler sans Docker")
        say(f"Compilation locale de {target}")
        run(["make", "-j", str(os.cpu_count() or 2), target], qmk)
    else:
        if not (shutil.which("docker") or shutil.which("podman")):
            die("ni arm-none-eabi-gcc ni Docker/Podman trouvés : installe l'un des deux")
        say(f"Compilation de {target} dans Docker (image ghcr.io/qmk/qmk_cli)")
        env = dict(os.environ, SKIP_FLASHING_SUPPORT="1")
        run(["sh", "util/docker_build.sh", target], qmk, env)
    uf2 = qmk / f"{KEYBOARD.replace('/', '_')}_{keymap_name}.uf2"
    if not uf2.is_file():
        die(f"{uf2.name} introuvable après la compilation")
    out = OUT_DIR / uf2.name
    shutil.copyfile(uf2, out)
    say(f"Firmware : {out.relative_to(HERE)}")
    return out


# --------------------------------------------------------------------------- USB (Linux)

def raw_hid_path():
    """/dev/hidrawN de l'interface raw HID (Vial) du Dactyl, ou None."""
    base = pathlib.Path("/sys/class/hidraw")
    if not base.is_dir():
        return None
    for dev in sorted(base.iterdir()):
        try:
            uevent = (dev / "device" / "uevent").read_text()
            desc = (dev / "device" / "report_descriptor").read_bytes()
        except OSError:
            continue
        if f"{VID:08X}:{PID:08X}" in uevent.upper() and RAW_USAGE_PAGE in desc:
            return pathlib.Path("/dev") / dev.name
    return None


def hid_send(payload, want_reply=True):
    path = raw_hid_path()
    if not path:
        return None
    try:
        fd = os.open(path, os.O_RDWR)
    except PermissionError:
        print(UDEV_HINT, file=sys.stderr)
        return None
    try:
        os.write(fd, b"\x00" + payload.ljust(RAW_SIZE, b"\x00"))   # 0 = pas d'ID de rapport
        if want_reply and select.select([fd], [], [], 1.0)[0]:
            return os.read(fd, RAW_SIZE)
        return b""
    except OSError:
        return b""          # le clavier a redémarré pendant l'échange
    finally:
        os.close(fd)


def rp2_mount():
    """Point de montage du disque RPI-RP2, en le montant avec udisksctl si besoin."""
    try:
        for line in open("/proc/mounts"):
            mnt = line.split()[1].replace("\\040", " ")
            if os.path.basename(mnt) == "RPI-RP2" and os.path.isfile(os.path.join(mnt, "INFO_UF2.TXT")):
                return mnt
    except OSError:
        pass
    dev = "/dev/disk/by-label/RPI-RP2"
    if os.path.exists(dev) and shutil.which("udisksctl"):
        r = subprocess.run(["udisksctl", "mount", "-b", dev, "--no-user-interaction"],
                           capture_output=True, text=True)
        if r.returncode == 0 and " at " in r.stdout:
            return r.stdout.strip().split(" at ", 1)[1].rstrip(".")
    return None


def bootsel_present():
    return os.path.exists("/dev/disk/by-label/RPI-RP2") or rp2_mount() is not None


def wait_for(pred, seconds):
    end = time.time() + seconds
    while time.time() < end:
        v = pred()
        if v:
            return v
        time.sleep(0.3)
    return None


def flash(uf2):
    if not sys.platform.startswith("linux"):
        say(f"Flash automatique géré seulement sous Linux. Mets le Pico en bootloader et copie {uf2} sur RPI-RP2.")
        return False
    if not bootsel_present():
        if raw_hid_path():
            say("Passage du clavier en bootloader par USB")
            hid_send(CMD_BOOTLOADER, want_reply=False)
        if not wait_for(bootsel_present, 6):
            say("Le clavier n'est pas passé en bootloader tout seul (firmware actuel trop ancien ?).\n"
                "    Appuie une fois sur Fn + Échap, ou BOOTSEL / double appui sur RESET… (60 s)")
            if not wait_for(bootsel_present, 60):
                die("disque RPI-RP2 introuvable")
    mnt = wait_for(rp2_mount, 10)
    if mnt:
        say(f"Copie sur {mnt}")
        shutil.copyfile(uf2, os.path.join(mnt, uf2.name))
        os.sync()
    elif shutil.which("picotool"):
        say("Flash avec picotool")
        run(["picotool", "load", "-x", str(uf2)], HERE)
    else:
        die("RPI-RP2 détecté mais pas monté : monte-le (ou installe picotool) et relance")
    return True


def reload_keymap():
    """Recharge keymap.c dans la mémoire du clavier (Vial garde sinon parfois l'ancienne)."""
    say("Attente du redémarrage du clavier")
    if not wait_for(raw_hid_path, 15):
        say("Clavier non revu en USB : si l'ancienne keymap reste active, rebranche-le et relance avec --reload-only")
        return
    time.sleep(0.5)
    reply = hid_send(CMD_KEYMAP_RESET)
    if reply is None:
        return
    say("Keymap chargée dans le clavier. Terminé.")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("keymap", nargs="?", type=pathlib.Path,
                    help="keymap.c généré par le site (défaut : celui de firmware/source)")
    ap.add_argument("--keymap-name", default="vial", help="dossier de keymap (défaut : vial)")
    ap.add_argument("--qmk", type=pathlib.Path, default=pathlib.Path(os.environ.get("VIAL_QMK", QMK_DEFAULT)),
                    help="arbre vial-qmk (défaut : ./vial-qmk, ou $VIAL_QMK)")
    ap.add_argument("--engine", choices=["auto", "local", "docker"], default="auto")
    ap.add_argument("--no-flash", action="store_true", help="compile sans flasher")
    ap.add_argument("--reload-only", action="store_true",
                    help="ne compile pas : recharge seulement keymap.c (du firmware flashé) dans le clavier")
    args = ap.parse_args()

    if args.reload_only:
        reload_keymap()
        return
    if args.keymap and not args.keymap.is_file():
        die(f"{args.keymap} introuvable")
    qmk = args.qmk.resolve()
    ensure_tree(qmk)
    sync_keyboard(qmk, args.keymap_name, args.keymap)
    uf2 = build(qmk, args.keymap_name, args.engine)
    if args.no_flash:
        return
    if flash(uf2) and args.keymap_name == "vial":
        reload_keymap()


if __name__ == "__main__":
    main()
