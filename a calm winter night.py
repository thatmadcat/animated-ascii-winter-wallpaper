#!/usr/bin/env python3
# winter night
#
# ascii pine forest, snow, campfire, cabin. windowed or as wallpaper.
#
# usage:
#   python  "winter night.py"
#   pythonw "winter night.py" --desktop            borderless, behind windows
#   pythonw "winter night.py" --wallpaper          every monitor
#   pythonw "winter night.py" --wallpaper primary   main only
#   pythonw "winter night.py" --wallpaper 1,2      those two
#   pythonw "winter night.py" --wallpaper-span     one scene across all
#   python  "winter night.py" --preset blizzard --seed 1234
#   python  "winter night.py" --config my.json
#   python  "winter night.py" --no-config
#   python  "winter night.py" --install
#
# keys (windowed):
#   esc/q quit  space pause  F11 full  d overlay  b wallpaper  m monitors
#   h help  o settings  p preset  r new forest  f species  +/- speed
#   w/W wind  s/S snow  n snowfall  a build-up  x direction  c/C fire
#   v/V flies  g glow  t/T sway  l cabin  k style  j trim
#
# on the desktop: ctrl+alt+o settings, ctrl+alt+w back to window, ctrl+alt+q quit
#
# settings go in %APPDATA%/WinterNight/settings.json, or
# ~/.config/WinterNight/settings.json elsewhere. --no-config skips the file.
#
# needs pillow
#todo: WorkerW hunt, 24H2
#todo: span + unplug crash
#todo: cap fglow on 4k
#todo: split into modules
#hack: band shear is a fudge

import argparse
import ctypes
import datetime
import glob
import hashlib
import json
import math
import os
import random
import re
import string
import subprocess
import sys
import time
from collections import namedtuple

# ---- console
# only here so double clicking doesnt leave a black box

def _cpids():
    # our console pids
    if os.name != "nt":
        return []
    try:
        k = ctypes.windll.kernel32
        k.GetConsoleProcessList.argtypes = [
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_uint32]
        k.GetConsoleProcessList.restype = ctypes.c_uint32
        cap = 8
        for _ in range(4):
            buf = (ctypes.c_uint32 * cap)()
            n = int(k.GetConsoleProcessList(buf, cap))
            if n <= 0:
                return []
            if n <= cap:
                return [int(p) for p in buf[:n]]
            cap = n
    except Exception:
        pass
    return []

def _exen(pid):
    # pid name, else ""
    if os.name != "nt" or pid <= 0:
        return ""
    k = ctypes.windll.kernel32
    h = None
    try:
        k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        k.OpenProcess.restype = ctypes.c_void_p
        k.QueryFullProcessImageNameW.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p,
            ctypes.POINTER(ctypes.c_uint32)]
        k.QueryFullProcessImageNameW.restype = ctypes.c_int
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        k.CloseHandle.restype = ctypes.c_int
        h = k.OpenProcess(0x1000, 0, int(pid))
        if not h:
            return ""
        sz = ctypes.c_uint32(1024)
        buf = ctypes.create_unicode_buffer(1024)
        if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(sz)):
            return os.path.basename(buf.value).lower()
    except Exception:
        pass
    finally:
        if h:
            try:
                k.CloseHandle(h)
            except Exception:
                pass
    return ""

def _ours():
    # only if all others are launchers
    if os.name != "nt":
        return False
    ps = _cpids()
    if not ps:
        return False
    others_ = [p for p in ps if p != os.getpid()]
    if not others_:
        return True
    return all(_ispy(_exen(p)) for p in others_)

def _ispy(img):
    return img in ("py.exe", "pyw.exe", "python.exe", "pythonw.exe", "python3.exe")

def _hidec():
    # kill the black flash
    if os.name != "nt":
        return
    try:
        k = ctypes.windll.kernel32
        u = ctypes.windll.user32
        k.GetConsoleWindow.argtypes = []
        k.GetConsoleWindow.restype = ctypes.c_void_p
        W = int(k.GetConsoleWindow() or 0)
        if not W:
            return
        if not _ours():
            return
        u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.ShowWindow.restype = ctypes.c_int
        u.ShowWindow(W, 0)
    except Exception:
        pass

def _pw():
    # pythonw next door
    ex = sys.executable or ""
    nm = os.path.basename(ex).lower()
    if nm in ("pythonw.exe", "pyw.exe"):
        return None
    if not nm.startswith("python"):
        return None
    c = os.path.join(os.path.dirname(ex), "pythonw.exe")
    return c if os.path.isfile(c) else None

def _rl(argv):
    # detach, dont wait
    if os.name != "nt" or getattr(sys, "frozen", False):
        return False
    w = _pw()
    if not w or not _ours():
        return False
    s = globals().get("__file__")
    if not s:
        return False
    s = os.path.abspath(s)
    try:
        subprocess.Popen(
            [w, s] + [str(a) for a in argv], cwd=os.path.dirname(s),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, close_fds=True,
            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0x00000008))
    except (OSError, ValueError):
        return False
    return True

def _ho():
    a = list(sys.argv[1:])
    if any(x in ("-h", "--help", "--install") for x in a):
        return
    ok = _rl(a)
    _hidec()
    if ok:
        raise SystemExit(0)

def _wl(det):
    lg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "winter_error.log")
    try:
        with open(lg, "w", encoding="utf-8") as f:
            f.write(det)
    except OSError:
        return ""
    return lg

def _serr():
    # pre tk crash, box or nothing
    import traceback
    d = traceback.format_exc()
    lg = _wl(d)
    if os.name != "nt":
        return
    try:
        k = ctypes.windll.kernel32
        k.GetConsoleWindow.restype = ctypes.c_void_p
        W = int(k.GetConsoleWindow() or 0)
        if W:
            u = ctypes.windll.user32
            u.IsWindowVisible.argtypes = [ctypes.c_void_p]
            u.IsWindowVisible.restype = ctypes.c_int
            if u.IsWindowVisible(ctypes.c_void_p(W)):
                return
    except Exception:
        pass
    try:
        sm = d.strip().splitlines()[-1]
    except IndexError:
        sm = "unknown startup error"
    try:
        mb = ctypes.windll.user32.MessageBoxW
        mb.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
        mb.restype = ctypes.c_int
        mb(None, "%s\n\nDetails were written to:\n%s" % (sm, lg) if lg else sm,
           "Winter Night", 0x10 | 0x10000 | 0x40000)
    except Exception:
        pass

if __name__ == "__main__":
    _ho()

try:
    import tkinter as tk
    from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageTk
except Exception:
    _serr()
    raise

APP_NAME = "Winter Night"
BG = (3, 5, 12)
DEFAULT_FPS = 30
MIN_FPS = 20
MAX_FPS = 60
CONFIG_DIR = "WinterNight"
CONFIG_NAME = "settings.json"
SETTINGS_VERSION = 1

# palette
PAL = {
    "sky_top": (3, 5, 14),
    "sky_mid": (7, 11, 27),
    "sky_low": (14, 20, 40),
    "sky_horizon": (28, 29, 44),
    "sky_warm": (49, 34, 27),
    "haze": (74, 92, 122),
    "tree_far_dim": (42, 55, 70),
    "tree_far": (64, 82, 100),
    "tree_far_bright": (104, 126, 146),
    "tree_dim": (46, 62, 68),
    "tree": (84, 104, 110),
    "tree_bright": (178, 198, 200),
    "tree_near": (22, 32, 38),
    "tree_near_mid": (58, 76, 82),
    "tree_near_bright": (214, 230, 228),
    "tree_shadow": (10, 16, 20),
    "tree_warm": (236, 184, 100),
    "bark": (66, 54, 44),
    "bark_light": (168, 142, 112),
    "bark_mid": (104, 87, 68),
    "bark_dim": (40, 33, 28),
    "bark_shadow": (22, 18, 15),
    "stone": (118, 122, 128),
    "stone_dim": (64, 70, 78),
    "ground_crest": (216, 232, 238),
    "ground_bright": (240, 248, 250),
    "ground": (120, 138, 148),
    "ground_dim": (66, 82, 96),
    "ground_shadow": (36, 48, 62),
    "ground_moon": (168, 196, 216),
    "ground_warm": (240, 172, 90),
    "ground_warm_hot": (255, 206, 120),
    "ground_warm_deep": (146, 82, 44),
    "snow": (250, 253, 255),
    "snow_mid": (214, 230, 238),
    "snow_far": (132, 154, 172),
    "star_feature": (255, 255, 255),
    "star": (206, 220, 232),
    "star_dim": (112, 134, 154),
    "star_faint": (66, 84, 104),
    "moon": (244, 248, 250),
    "moon_dim": (176, 192, 204),
    "moon_surface": (206, 218, 226),
    "moon_halo": (150, 184, 222),
    "aurora_far": (38, 96, 90),
    "aurora_mid": (82, 178, 148),
    "aurora_bright": (152, 234, 192),
    "aurora_dim": (26, 66, 68),
    "meteor": (226, 242, 255),
    "meteor_dim": (118, 152, 184),
    "holly": (88, 148, 104),
    "holly_bright": (158, 212, 166),
    "berry": (212, 96, 88),
    "fire_core": (255, 252, 224),
    "fire_bright": (255, 232, 150),
    "fire_mid": (255, 186, 72),
    "fire_outer": (226, 106, 38),
    "fire_deep": (138, 44, 22),
    "ember": (255, 180, 78),
    "ember_hot": (255, 240, 190),
    "fly": (235, 255, 160),
    "smoke_warm": (164, 140, 120),
    "smoke_light": (144, 158, 172),
    "smoke": (92, 106, 120),
    "smoke_dim": (58, 70, 84),
    "bar_bg": (6, 9, 15),
    "bar_bg_top": (13, 19, 28),
    "bar_edge": (36, 52, 70),
    "bar_fg": (124, 144, 158),
    "bar_bright": (202, 220, 228),
    "bar_accent": (232, 170, 96),
    "panel": (6, 9, 14),
    "panel_edge": (38, 54, 70),
    "panel_glow": (226, 160, 86),
}

FOL = "######AA/\\"
EDG = "/\\"
BRNCH = "-~_"
TSNOW = "*'"

PRES = (
    {"name": "classic", "speed": 1.0, "wind": 2.0, "snow": 3.0,
     "fire": 3.4, "flies": 0.6, "glow": True, "sway": True, "forest": "dense"},
    {"name": "calm", "speed": 1.0, "wind": 0.6, "snow": 1.8,
     "fire": 0.9, "flies": 0.4, "glow": True, "sway": True, "forest": "dense"},
    {"name": "blizzard", "speed": 1.0, "wind": 6.5, "snow": 6.0,
     "fire": 1.7, "flies": 0.0, "glow": True, "sway": True, "forest": "dense"},
    {"name": "still", "speed": 1.0, "wind": 0.0, "snow": 0.9,
     "fire": 1.0, "flies": 1.2, "glow": True, "sway": True, "forest": "dense"},
    {"name": "emberlight", "speed": 1.0, "wind": 1.2, "snow": 3.4,
     "fire": 2.3, "flies": 0.8, "glow": True, "sway": True, "forest": "dense"},
    {"name": "wildwood", "speed": 1.0, "wind": 3.2, "snow": 4.0,
     "fire": 2.6, "flies": 0.4, "glow": True, "sway": True, "forest": "dense"},
)

# share/fall/wind/sway/glyphs/colour/big/trail
SLayer = namedtuple(
    "SLayer", "share fall_speed wind_factor sway glyphs color big_flake trail")
LAYERS = (
    SLayer(0.35, (0.4, 1.0), 0.35, 0.20, ".,'", "snow_far", False, False),
    SLayer(0.35, (0.8, 1.6), 0.70, 0.40, "+*'", "snow_mid", False, True),
    SLayer(0.30, (1.2, 2.4), 1.00, 0.60, "*", "snow", True, True),
)

SDIRS = ("right", "left", "random", "down")
SDIR_LBL = {"right": "right", "left": "left", "random": "rand", "down": "down"}

RAND_RATE = 0.40
FTYPES = ("matched", "mixed", "alpine", "wildwood")
FTYPE_LBL = {"matched": "matched", "mixed": "mixed", "alpine": "alpine",
             "wildwood": "wildwood"}

CSTYLES = ("classic", "a-frame", "barn")
CSTYLE_LBL = {"classic": "classic", "a-frame": "a-frame", "barn": "barn"}

# width/jitter/gap/fill/tier_mul
BUSH_PROF = {
    "spruce": {"width": 1.00, "jitter": 1.00, "gap": 0.03, "fill": 1.00,
               "tier_mul": 1.00},
    "fir": {"width": 0.80, "jitter": 0.55, "gap": 0.02, "fill": 1.05,
            "tier_mul": 1.15},
    "pine": {"width": 1.16, "jitter": 1.35, "gap": 0.10, "fill": 0.85,
             "tier_mul": 0.82},
}

FONTS = (
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\CascadiaMono.ttf",
    r"C:\Windows\Fonts\lucon.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
)

def cl(v, lo, hi):
    return max(lo, min(hi, v))

def nd(v):
    # direction string -> one of four
    v = str(v or "right").strip().lower()
    if v in ("left", "l"):
        return "left"
    if v in ("random", "rand", "~", "?"):
        return "random"
    if v in ("down", "d", "straight", "vertical"):
        return "down"
    return "right"

def ty(v, d=False):
    # json gives strings, be lax
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    if type(v) == str:
        return v.strip().lower() in ("1", "true", "yes", "on")
    return d

def cpath():
    b = os.environ.get("APPDATA")
    if b:
        return os.path.join(b, CONFIG_DIR, CONFIG_NAME)
    return os.path.join(os.path.expanduser("~"), ".config", CONFIG_DIR, CONFIG_NAME)

def lcfg(p):
    # any failure = no settings
    if not p:
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError, TypeError):
        return {}
    return d if isinstance(d, dict) else {}

def scfg(p, d):
    # write then replace
    if not p:
        return False
    try:
        dr = os.path.dirname(p)
        if dr:
            os.makedirs(dr, exist_ok=True)
        t = p + ".tmp"
        with open(t, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(t, p)
        return True
    except OSError:
        return False

def hx(c):
    return "#%02x%02x%02x" % c

def _rad(w, h, power=2.0, peak=255):
    # small source, upscale
    sm = 96
    m = Image.new("L", (sm, sm), 0)
    px = m.load()
    c = (sm - 1) / 2.0
    for y in range(sm):
        for x in range(sm):
            d = math.hypot(x - c, y - c) / c
            if d < 1.0:
                px[x, y] = int(peak * (1.0 - d) ** power)
    return m.resize((max(2, int(w)), max(2, int(h))), Image.BICUBIC)

def mx(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))

def _pc(dst, src, msk, x, y):
    # crop, dont wrap
    x, y = int(x), int(y)
    l, t = max(0, -x), max(0, -y)
    r = min(src.width, dst.width - x)
    b = min(src.height, dst.height - y)
    if r <= l or b <= t:
        return
    if (l, t, r, b) != (0, 0, src.width, src.height):
        src = src.crop((l, t, r, b))
        msk = msk.crop((l, t, r, b))
    dst.paste(src, (max(0, x), max(0, y)), msk)

def _vig(w, h, k=96):
    # dark corners
    sm = 128
    m = Image.new("L", (sm, sm), 0)
    px = m.load()
    c = (sm - 1) / 2.0
    for y in range(sm):
        for x in range(sm):
            d = math.hypot((x - c) / c, (y - c) / c) / math.sqrt(2.0)
            sh = cl((d - 0.34) / 0.66, 0.0, 1.0)
            px[x, y] = int(k * sh ** 1.55)
    return m.resize((max(2, int(w)), max(2, int(h))), Image.BICUBIC)

def _ton():
    if os.name != "nt":
        return
    try:
        ctypes.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass

def _toff():
    if os.name != "nt":
        return
    try:
        ctypes.windll.winmm.timeEndPeriod(1)
    except Exception:
        pass

SC_MODES = (
    ("Winter Night", "", "Winter Night"),
    ("Winter Night - Desktop", "--desktop", "Winter Night behind other windows"),
    ("Winter Night - Wallpaper", "--wallpaper all", "Winter Night as the wallpaper"),
)

def ddir():
    # real desktop folder
    if os.name != "nt":
        return ""
    try:
        sh = ctypes.windll.shell32
        sh.SHGetFolderPathW.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                        ctypes.c_void_p, ctypes.c_uint32,
                                        ctypes.c_wchar_p]
        sh.SHGetFolderPathW.restype = ctypes.c_int
        b = ctypes.create_unicode_buffer(1024)
        if sh.SHGetFolderPathW(None, 0x0010, None, 0, b) == 0:
            if b.value and os.path.isdir(b.value):
                return b.value
    except Exception:
        pass
    fb = os.path.join(os.path.expanduser("~"), "Desktop")
    return fb if os.path.isdir(fb) else ""

def _mkln(tgt, wd, lks):
    # powershell, no pywin32
    if os.name != "nt":
        return [p for p, _, _ in lks]
    rt = os.environ.get("SystemRoot") or r"C:\Windows"
    ps = os.path.join(rt, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    if not os.path.isfile(ps):
        ps = "powershell.exe"
    es = []
    for i in range(len(lks)):
        es.append("@{ Link = $env:WINTER_LINK_%d; Args = $env:WINTER_ARGS_%d; "
                  "Text = $env:WINTER_DESC_%d }" % (i, i, i))
    sc = "\n".join((
        "$ErrorActionPreference = 'Stop'",
        "$shell = New-Object -ComObject WScript.Shell",
        "$defs = @(" + ",".join(es) + ")",
        "foreach ($def in $defs) {",
        "  $link = $shell.CreateShortcut($def.Link)",
        "  $link.TargetPath = $env:WINTER_TARGET",
        "  $link.Arguments = $def.Args",
        "  $link.WorkingDirectory = $env:WINTER_WORKDIR",
        "  $link.Description = $def.Text",
        "  $link.Save()",
        "}",
    ))
    env = dict(os.environ)
    env.update(WINTER_TARGET=tgt, WINTER_WORKDIR=wd)
    for i, (p, a, d) in enumerate(lks):
        env["WINTER_LINK_%d" % i] = p
        env["WINTER_ARGS_%d" % i] = a
        env["WINTER_DESC_%d" % i] = d
    try:
        r = subprocess.run(
            [ps, "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", sc],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=45,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
    except (OSError, subprocess.SubprocessError):
        return [p for p, _, _ in lks]
    if r.returncode != 0:
        return [p for p, _, _ in lks]
    return [p for p, _, _ in lks if not (os.path.isfile(p) and os.path.getsize(p) > 0)]

def mksc(d=None):
    if os.name != "nt":
        return [], [], ["Desktop shortcuts are only available on Windows."]
    dk = d or ddir()
    if not dk:
        return [], [], ["The Desktop folder could not be found."]
    ex = _pw() or sys.executable or ""
    if not ex or not os.path.isfile(ex):
        return [], [], ["The Python executable could not be found."]
    sp = globals().get("__file__") or ""
    sp = os.path.abspath(sp) if sp else ""
    if not sp or not os.path.isfile(sp):
        return [], [], ["This script could not be located."]
    wd = os.path.dirname(sp)
    lks = []
    for nm, xt, ds in SC_MODES:
        ln = os.path.join(dk, nm + ".lnk")
        a = '"%s"' % sp
        if xt:
            a += " " + xt
        lks.append((ln, a, ds))
    miss = _mkln(ex, wd, lks)
    return ([p for p, _, _ in lks if p not in miss],
            [os.path.basename(p) for p in miss], [])

def _dpi():
    # else blurry when scaled
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

def gf(sz):
    # first font that loads
    for p in FONTS:
        if p and os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except OSError:
                pass
    for nm in ("consola.ttf", "Consolas", "DejaVuSansMono.ttf", "Menlo"):
        try:
            return ImageFont.truetype(nm, sz)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=sz)
    except TypeError:
        return ImageFont.load_default()

def fsz(w, h):
    # glyph size off canvas size
    k = cl(min(w / 1500.0, h / 860.0), 1.0, 3.2)
    return max(10, int(round(13 * k)))

# ---- win32
GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
WS_POPUP = 0x80000000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040
HWND_BOTTOM = 1
HWND_TOP = 0
WM_PAINT = 0x000F
WM_ERASEBKGND = 0x0014
WM_DESTROY = 0x0002
CS_HREDRAW = 0x0002
CS_VREDRAW = 0x0001
BI_RGB = 0
DIB_RGB_COLORS = 0
SRCCOPY = 0x00CC0020
RDW_INVALIDATE = 0x0001
RDW_ERASE = 0x0004
RDW_ALLCHILDREN = 0x0080
RDW_UPDATENOW = 0x0100
RDW_FRAME = 0x0400

class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", _RECT),
                ("rcWork", _RECT), ("dwFlags", ctypes.c_ulong)]

class _PAINTSTRUCT(ctypes.Structure):
    _fields_ = [("hdc", ctypes.c_void_p), ("fErase", ctypes.c_int),
                ("rcPaint", _RECT), ("fRestore", ctypes.c_int),
                ("fIncUpdate", ctypes.c_int), ("rgbReserved", ctypes.c_ubyte * 32)]

class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32),
                ("biHeight", ctypes.c_int32), ("biPlanes", ctypes.c_uint16),
                ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_int32),
                ("biYPelsPerMeter", ctypes.c_int32), ("biClrUsed", ctypes.c_uint32),
                ("biClrImportant", ctypes.c_uint32)]

class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", ctypes.c_uint32 * 3)]

class _WNDCLASS(ctypes.Structure):
    _fields_ = [("style", ctypes.c_uint), ("lpfnWndProc", ctypes.c_void_p),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", ctypes.c_void_p), ("hIcon", ctypes.c_void_p),
                ("hCursor", ctypes.c_void_p), ("hbrBackground", ctypes.c_void_p),
                ("lpszMenuName", ctypes.c_wchar_p), ("lpszClassName", ctypes.c_wchar_p)]

if os.name == "nt":
    _WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_ssize_t)
    _MONITORENUMPROC = ctypes.WINFUNCTYPE(
        ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
        ctypes.POINTER(_RECT), ctypes.c_ssize_t)
    _WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_void_p,
                                  ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
else:
    _WNDENUMPROC = None
    _MONITORENUMPROC = None
    _WNDPROC = None

_RDY = False

def _u():
    # argtypes once
    global _RDY
    if os.name != "nt":
        return None
    u = ctypes.windll.user32
    if _RDY:
        return u
    try:
        u.GetParent.argtypes = [ctypes.c_void_p]
        u.GetParent.restype = ctypes.c_void_p
        u.SetParent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        u.SetParent.restype = ctypes.c_void_p
        u.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
        u.FindWindowW.restype = ctypes.c_void_p
        u.FindWindowExW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.c_wchar_p, ctypes.c_wchar_p]
        u.FindWindowExW.restype = ctypes.c_void_p
        u.SendMessageTimeoutW.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t,
            ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(ctypes.c_size_t)]
        u.SendMessageTimeoutW.restype = ctypes.c_size_t
        u.EnumWindows.argtypes = [_WNDENUMPROC, ctypes.c_ssize_t]
        u.EnumWindows.restype = ctypes.c_int
        u.EnumDisplayMonitors.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, _MONITORENUMPROC, ctypes.c_ssize_t]
        u.EnumDisplayMonitors.restype = ctypes.c_int
        u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_MONITORINFO)]
        u.GetMonitorInfoW.restype = ctypes.c_int
        u.IsWindowVisible.argtypes = [ctypes.c_void_p]
        u.IsWindowVisible.restype = ctypes.c_int
        u.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
        u.GetClassNameW.restype = ctypes.c_int
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_uint]
        u.SetWindowPos.restype = ctypes.c_int
        u.ScreenToClient.argtypes = [ctypes.c_void_p, ctypes.POINTER(_POINT)]
        u.ScreenToClient.restype = ctypes.c_int
        u.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(_RECT)]
        u.GetWindowRect.restype = ctypes.c_int
        if hasattr(u, "GetWindowLongPtrW"):
            u.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
            u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
            u.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
            u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.GetAsyncKeyState.argtypes = [ctypes.c_int]
        u.GetAsyncKeyState.restype = ctypes.c_short
        u.GetForegroundWindow.argtypes = []
        u.GetForegroundWindow.restype = ctypes.c_void_p
        u.DefWindowProcW.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                     ctypes.c_size_t, ctypes.c_ssize_t]
        u.DefWindowProcW.restype = ctypes.c_ssize_t
        u.RegisterClassW.argtypes = [ctypes.POINTER(_WNDCLASS)]
        u.RegisterClassW.restype = ctypes.c_ushort
        u.CreateWindowExW.argtypes = [
            ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        u.CreateWindowExW.restype = ctypes.c_void_p
        u.DestroyWindow.argtypes = [ctypes.c_void_p]
        u.DestroyWindow.restype = ctypes.c_int
        u.InvalidateRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        u.InvalidateRect.restype = ctypes.c_int
        u.UpdateWindow.argtypes = [ctypes.c_void_p]
        u.UpdateWindow.restype = ctypes.c_int
        u.BeginPaint.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PAINTSTRUCT)]
        u.BeginPaint.restype = ctypes.c_void_p
        u.EndPaint.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PAINTSTRUCT)]
        u.EndPaint.restype = ctypes.c_int
        u.GetClientRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(_RECT)]
        u.GetClientRect.restype = ctypes.c_int
        u.RedrawWindow.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                   ctypes.c_void_p, ctypes.c_uint]
        u.RedrawWindow.restype = ctypes.c_int
        g = ctypes.windll.gdi32
        g.StretchDIBits.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.POINTER(_BITMAPINFO), ctypes.c_uint, ctypes.c_uint]
        g.StretchDIBits.restype = ctypes.c_int
        _RDY = True
    except Exception:
        _RDY = True
    return u

def _gs(u, w, i):
    if hasattr(u, "GetWindowLongPtrW"):
        return int(u.GetWindowLongPtrW(w, i)) & 0xFFFFFFFF
    return int(u.GetWindowLongW(w, i)) & 0xFFFFFFFF

def _ss(u, w, i, v):
    v &= 0xFFFFFFFF
    if hasattr(u, "SetWindowLongPtrW"):
        return u.SetWindowLongPtrW(w, i, v)
    return u.SetWindowLongW(w, i, v)

def _thw(win):
    # tk wraps it one down
    try:
        win.update_idletasks()
        inr = int(win.winfo_id())
    except Exception:
        return 0
    u = _u()
    if u is None:
        return inr
    p = u.GetParent(inr)
    return int(p or inr)

def _ms():
    u = _u()
    if u is None:
        return []
    out = list()

    def cb(h, _d, _r, _x):
        inf = _MONITORINFO()
        inf.cbSize = ctypes.sizeof(_MONITORINFO)
        if u.GetMonitorInfoW(h, ctypes.byref(inf)):
            r = inf.rcMonitor
            out.append({"x": r.left, "y": r.top, "w": max(1, r.right - r.left),
                        "h": max(1, r.bottom - r.top), "primary": bool(inf.dwFlags & 1)})
        return 1

    try:
        u.EnumDisplayMonitors(None, None, _MONITORENUMPROC(cb), 0)
    except Exception:
        return []
    return out

def _pm(spec, fw, fh):
    # "all" / "primary" / "1,2"
    ms = _ms()
    if not ms:
        ms = [{"x": 0, "y": 0, "w": fw, "h": fh, "primary": True}]
    ms.sort(key=lambda m: (not m["primary"], m["x"], m["y"]))
    for i, m in enumerate(ms, 1):
        m["index"] = i
    spec = (spec or "all").strip().lower()
    if spec in ("all", "every", "*"):
        return ms
    if spec in ("primary", "main"):
        pr = [m for m in ms if m["primary"]]
        return pr or ms[:1]
    wn = set()
    for pt in spec.replace(" ", "").split(","):
        if not pt:
            continue
        try:
            wn.add(int(pt))
        except ValueError:
            wn = set()
            break
    gt = [m for m in ms if m["index"] in wn]
    return gt or ms[:1]

def _hic(w):
    u = _u()
    if u is None or not w:
        return False
    return bool(u.FindWindowExW(w, None, "SHELLDLL_DefView", None))

def _fh(debug=False):
    # find the WorkerW behind the icons. explorer shuffles these so there
    # are three tries and a nudge
    u = _u()
    if u is None:
        return []
    found_ = []
    ms = _ms()
    minA = (min(m["w"] * m["h"] for m in ms) if ms else 1)

    def note(msg):
        if debug:
            print("[wallpaper]", msg, flush=True)

    def addW(w):
        w = int(w or 0)
        if w and w not in found_:
            found_.append(w)

    def scan():
        del found_[:]
        pr = u.FindWindowW("Progman", None)
        if pr:
            c = u.FindWindowExW(pr, None, "WorkerW", None)
            while c:
                addW(c)
                c = u.FindWindowExW(pr, c, "WorkerW", None)

        def ws(h, _d):
            sh = u.FindWindowExW(h, None, "SHELLDLL_DefView", None)
            if sh:
                addW(h)
                addW(u.FindWindowExW(None, h, "WorkerW", None))
            return 1

        u.EnumWindows(_WNDENUMPROC(ws), 0)

        def em(h, _d):
            b = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(h, b, 64)
            if b.value == "WorkerW" and u.IsWindowVisible(h):
                if not _hic(h):
                    addW(h)
            return 1

        u.EnumWindows(_WNDENUMPROC(em), 0)

    def usableW(w):
        # visible, big, child of Progman or WorkerW
        if not w or not u.IsWindowVisible(w):
            return False
        if _ar(w) < minA * 0.5:
            return False
        p = int(u.GetParent(w) or 0)
        if p:
            b = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(p, b, 64)
            if b.value not in ("Progman", "WorkerW"):
                return False
        return True

    def hs():
        # no icons first, then biggest
        cd = [w for w in found_ if usableW(w)]
        if debug:
            for w in cd:
                note("candidate %#x area=%d shell=%s parent=%#x" % (
                    w, _ar(w), _hic(w), int(u.GetParent(w) or 0)))
        return sorted(cd, key=lambda w: (_hic(w), -_ar(w)))

    try:
        scan()
        rs = hs()
        if rs and any(not _hic(w) for w in rs):
            note("using existing host")
            return rs

        pr = u.FindWindowW("Progman", None)
        if pr:
            # 0x052C spawns the wall layer. three payloads, the wparam moved
            note("no wall layer yet, nudging Progman")
            rp = ctypes.c_size_t()
            for wp, lp in ((0xD, 0), (0xD, 1), (0, 0)):
                u.SendMessageTimeoutW(pr, 0x052C, wp, lp, 0x0002, 400, ctypes.byref(rp))
            time.sleep(0.45)
            scan()
            rs = hs()
        note("hosts: %s" % ", ".join("%#x" % w for w in rs))
        return rs
    except Exception as e:
        note("scan failed: %r" % (e,))
        return [w for w in found_ if usableW(w)]

def _cv(w, m):
    # spans the monitor?
    u = _u()
    if u is None or not w:
        return False
    try:
        r = _RECT()
        if not u.GetWindowRect(w, ctypes.byref(r)):
            return False
        if r.right <= r.left or r.bottom <= r.top:
            return False
        return (m["x"] >= r.left - 1 and m["y"] >= r.top - 1
                and m["x"] + m["w"] <= r.right + 1
                and m["y"] + m["h"] <= r.bottom + 1)
    except Exception:
        return False

def _ar(w):
    u = _u()
    if u is None or not w:
        return 0
    try:
        r = _RECT()
        if not u.GetWindowRect(w, ctypes.byref(r)):
            return 0
        return max(0, r.right - r.left) * max(0, r.bottom - r.top)
    except Exception:
        return 0

def _at(w, wk, m):
    # reparent + size
    u = _u()
    if not w or not wk:
        return False
    try:
        st = _gs(u, w, GWL_STYLE)
        st = (st & ~WS_POPUP) | WS_CHILD | WS_VISIBLE
        _ss(u, w, GWL_STYLE, st)
        ex = _gs(u, w, GWL_EXSTYLE)
        ex |= WS_EX_NOACTIVATE | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW
        _ss(u, w, GWL_EXSTYLE, ex)
        u.SetParent(w, wk)
        pt = _POINT(m["x"], m["y"])
        u.ScreenToClient(wk, ctypes.byref(pt))
        return bool(u.SetWindowPos(w, HWND_TOP, pt.x, pt.y, m["w"], m["h"],
                                   SWP_NOACTIVATE | SWP_SHOWWINDOW | SWP_FRAMECHANGED))
    except Exception:
        return False

class wsurf:
    # raw win32 child we blit into. tk cant parent onto a foreign hwnd
    _cls = "WinterNightWallpaper"
    _prc = None
    _wns = {}

    @classmethod
    def reg(cls):
        if os.name != "nt":
            return False
        if cls._prc is not None:
            return True
        u = _u()
        if u is None:
            return False
        try:
            k = ctypes.windll.kernel32
            k.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
            k.GetModuleHandleW.restype = ctypes.c_void_p
            prc = _WNDPROC(cls._dsp)
            wc = _WNDCLASS()
            wc.style = CS_HREDRAW | CS_VREDRAW
            wc.lpfnWndProc = ctypes.cast(prc, ctypes.c_void_p)
            wc.hInstance = k.GetModuleHandleW(None)
            wc.lpszClassName = cls._cls
            a = u.RegisterClassW(ctypes.byref(wc))
            if not a and ctypes.get_last_error() != 1410:   # 1410 = there already
                return False
            cls._prc = prc
            return True
        except Exception:
            return False

    @classmethod
    def _dsp(cls, w, msg, wp, lp):
        # WM_PAINT only
        u = _u()
        try:
            if msg == WM_PAINT:
                d = cls._wns.get(int(w))
                if d is not None and d["bits"] is not None:
                    ps = _PAINTSTRUCT()
                    hdc = u.BeginPaint(w, ctypes.byref(ps))
                    ctypes.windll.gdi32.StretchDIBits(
                        hdc, 0, 0, d["w"], d["h"], 0, 0, d["w"], d["h"],
                        d["bits"], ctypes.byref(d["bmi"]), DIB_RGB_COLORS, SRCCOPY)
                    u.EndPaint(w, ctypes.byref(ps))
                return 0
            if msg == WM_ERASEBKGND:
                return 1      # we cover every px
            if msg == WM_DESTROY:
                cls._wns.pop(int(w), None)
                return 0
        except Exception:
            pass
        return u.DefWindowProcW(w, msg, wp, lp)

    def __init__(self, wk, m):
        if not self.reg():
            raise OSError("wallpaper layer unavailable")
        u = _u()
        self.wk = int(wk)
        self.m = dict(m)
        self.crop = None
        self.w = int(m["w"])
        self.h = int(m["h"])
        pt = _POINT(m["x"], m["y"])
        u.ScreenToClient(wk, ctypes.byref(pt))
        # -biHeight = top down, matches tobytes
        self.bmi = _BITMAPINFO()
        hd = self.bmi.bmiHeader
        hd.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        hd.biWidth = self.w
        hd.biHeight = -self.h
        hd.biPlanes = 1
        hd.biBitCount = 32
        hd.biCompression = BI_RGB
        k = ctypes.windll.kernel32
        k.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
        k.GetModuleHandleW.restype = ctypes.c_void_p
        ins = k.GetModuleHandleW(None)
        w = u.CreateWindowExW(
            WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT,
            self._cls, "", WS_CHILD | WS_VISIBLE, pt.x, pt.y, self.w, self.h,
            wk, None, ins, None)
        if not w:
            raise OSError("could not create wallpaper window")
        self.hwnd = int(w)
        self._raw = None
        self._wns[self.hwnd] = {"w": self.w, "h": self.h, "bmi": self.bmi, "bits": None}
        if not _hic(wk):
            if not _at(self.hwnd, wk, m):
                self.ds()
                raise OSError("could not attach wallpaper window")
        # verify, explorer drops the reparent silently sometimes
        p = int(u.GetParent(self.hwnd) or 0)
        if (p != self.wk or not u.IsWindowVisible(self.hwnd)
                or not _cv(self.wk, self.m)):
            self.ds()
            raise OSError("wallpaper window is not on a visible host")

    def show(self, img, crop=None):
        if not self.hwnd:
            return
        if crop is not None:
            img = img.crop(crop)
        if img.size != (self.w, self.h):
            img = img.resize((self.w, self.h), Image.NEAREST)
        raw_ = img.tobytes("raw", "BGRX")     # BGRX not RGB
        self._raw = raw_
        self._wns[self.hwnd]["bits"] = ctypes.c_char_p(raw_)
        u = _u()
        u.InvalidateRect(self.hwnd, None, False)
        u.UpdateWindow(self.hwnd)

    def ds(self):
        if not self.hwnd:
            return
        self._wns.pop(self.hwnd, None)
        try:
            _u().DestroyWindow(self.hwnd)
        except Exception:
            pass
        self.hwnd = 0
        self._raw = None

def _rh(wks):
    # make the desktop repaint
    u = _u()
    if u is None:
        return
    for w in set(wks):
        try:
            u.RedrawWindow(w, None, None, RDW_INVALIDATE | RDW_ERASE
                           | RDW_ALLCHILDREN | RDW_UPDATENOW | RDW_FRAME)
        except Exception:
            pass

def rwall():
    # put theirs back
    u = _u()
    if u is None:
        return
    p = ""
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop")
        try:
            p, _t = winreg.QueryValueEx(k, "Wallpaper")
        finally:
            k.Close()
    except Exception:
        p = ""
    if not p or not os.path.exists(p):
        return
    try:
        u.SystemParametersInfoW.argtypes = [ctypes.c_uint, ctypes.c_uint,
                                            ctypes.c_void_p, ctypes.c_uint]
        u.SystemParametersInfoW.restype = ctypes.c_int
        u.SystemParametersInfoW(0x0014, 0, ctypes.c_wchar_p(p), 0x0001 | 0x0002)
    except Exception:
        pass

class atl:
    # glyph masks and tiles, once per scene
    def __init__(self, w, h):
        self.fnt = gf(fsz(w, h))
        a, d = self.fnt.getmetrics()
        self.cw = max(4, int(round(self.fnt.getlength("M"))))
        self.ch = max(6, a + d)
        self.msk = {}
        self.sld = {}
        self.stp = {}
        self.blm = self._mkb()
        self.bsl = {}
        self.ff = gf(max(8, int(round(fsz(w, h) * 1.55))))
        self.fmk = self._mkf()
        self.fsl = {}

    def mk(self, ch):
        m = self.msk.get(ch)
        if m is None:
            m = Image.new("L", (self.cw, self.ch), 0)
            ImageDraw.Draw(m).text((0, 0), ch, font=self.fnt, fill=255)
            self.msk[ch] = m
        return m

    def sd(self, k):
        t = self.sld.get(k)
        if t is None:
            t = Image.new("RGB", (self.cw, self.ch), PAL[k])
            self.sld[k] = t
        return t

    def fs(self, k):
        t = self.fsl.get(k)
        if t is None:
            t = Image.new("RGB", self.fmk.size, PAL[k])
            self.fsl[k] = t
        return t

    def bs(self, k):
        t = self.bsl.get(k)
        if t is None:
            t = Image.new("RGB", self.blm.size, PAL[k])
            self.bsl[k] = t
        return t

    def sp(self, ch, col):
        k = (ch, col)
        t = self.stp.get(k)
        if t is None:
            t = Image.new("RGBA", (self.cw, self.ch), PAL[col] + (255,))
            t.putalpha(self.mk(ch))
            self.stp[k] = t
        return t

    def _mkf(self):
        # big flake at 2x
        w, h = self.cw * 2, self.ch * 2
        m = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(m)
        b = d.textbbox((0, 0), "*", font=self.ff)
        x = (w - (b[2] - b[0])) // 2 - b[0]
        y = (h - (b[3] - b[1])) // 2 - b[1]
        d.text((x, y), "*", font=self.ff, fill=255)
        return m

    def _mkb(self):
        # 5x cell, quadratic falloff
        w, h = self.cw * 5, self.ch * 5
        im = Image.new("L", (w, h), 0)
        px = im.load()
        cx, cy = w / 2.0, h / 2.0
        r = min(w, h) / 2.0
        for y in range(h):
            for x in range(w):
                d = math.hypot(x - cx, y - cy) / r
                if d < 1.0:
                    px[x, y] = int(62 * (1.0 - d) ** 2.25)
        return im

class flk:
    __slots__ = ("x", "y", "fall", "sway", "phase", "char", "layer")

    def __init__(self, c, r, spread=False):
        self.layer = random.choices((0, 1, 2), weights=[L.share for L in LAYERS])[0]
        self.again(c, r, spread)

    def again(self, c, r, spread=False):
        s = LAYERS[self.layer]
        self.x = random.uniform(-3.0, c + 3.0)
        self.y = random.uniform(-r, 0.0) if spread else random.uniform(-5.0, 0.0)
        self.fall = random.uniform(*s.fall_speed)
        self.sway = s.sway * random.uniform(0.7, 1.3)
        self.phase = random.uniform(0.0, math.tau)
        self.char = random.choice(s.glyphs)

    def wrap(self, c, side):
        if side > 0:
            self.x = -random.uniform(0.5, 2.5)
        else:
            self.x = c + random.uniform(0.5, 2.5)

class emb:
    __slots__ = ("x", "y", "px", "py", "rise", "phase", "life", "max_life", "char")

    def __init__(self, fx, fy):
        self.again(fx, fy)
        self.life = random.uniform(0.2, 0.8) * self.max_life

    def again(self, fx, fy):
        self.x = fx + random.uniform(-1.4, 1.4)
        self.y = fy - random.uniform(0.0, 1.5)
        self.px = self.x
        self.py = self.y
        self.rise = random.uniform(1.8, 4.2)
        self.phase = random.uniform(0.0, math.tau)
        self.max_life = random.uniform(2.2, 5.0)
        self.life = self.max_life
        self.char = random.choice("*+.'")

class smk:
    __slots__ = ("x", "y", "rise", "phase", "life", "max_life")

    def __init__(self, fx, fy, spread=False):
        self.again(fx, fy, spread)

    def again(self, fx, fy, spread=False):
        self.x = fx + random.uniform(-1.2, 1.2)
        self.y = fy - random.uniform(3.0, 9.0) if spread else fy - 3.0
        self.rise = random.uniform(0.9, 2.0)
        self.phase = random.uniform(0.0, math.tau)
        self.max_life = random.uniform(3.8, 7.0)
        self.life = random.uniform(0.3, 1.0) * self.max_life

class fly:
    __slots__ = ("x", "y", "vx", "vy", "phase", "blink")

    def __init__(self, c, top, bot):
        self.x = random.uniform(0.0, max(c - 1, 1))
        self.y = random.uniform(top, bot)
        self.vx = random.uniform(-1.2, 1.2)
        self.vy = random.uniform(-0.4, 0.4)
        self.phase = random.uniform(0.0, math.tau)
        self.blink = random.uniform(1.6, 4.0)

class mot:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "char", "color", "kind")

    def __init__(self, x, y, kind="steam"):
        self.kind = kind
        self.x = x
        self.y = y
        if kind == "land":
            self.vx = random.uniform(-0.18, 0.18)
            self.vy = -random.uniform(0.12, 0.38)
            self.life = self.max_life = random.uniform(0.28, 0.55)
            self.char = random.choice(".'")
            self.color = random.choice(("snow_mid", "snow_far"))
        else:
            self.vx = random.uniform(-0.22, 0.22)
            self.vy = -random.uniform(0.7, 1.7)
            self.life = self.max_life = random.uniform(0.5, 1.15)
            self.char = random.choice(".'`:")
            self.color = random.choice(("smoke_light", "smoke", "smoke_warm"))

def hnd(scs):
    # pass flakes to the next monitor
    if len(scs) < 2:
        for s in scs:
            s.handoffs.clear()
        return
    for i, s in enumerate(scs):
        for f, side, yf in s.handoffs:
            if side > 0:
                tg = scs[(i + 1) % len(scs)]
                f.x = -2.0
            else:
                tg = scs[(i - 1) % len(scs)]
                f.x = tg.cols + 2.0
            f.y = cl(yf * tg.rows, -4.0, tg.rows + 1.0)
            tg.snow.append(f)
        s.handoffs.clear()

class Scn:
    def __init__(self, width, height, chrome=True, seed=1, preset=0,
                 settings=None, show_hint=True, target_fps=DEFAULT_FPS,
                 preset_data=None, preset_name=None):
        self.W = max(320, int(width))
        self.H = max(240, int(height))
        self.chrome = chrome
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        self.preset_index = int(cl(int(preset), 0, len(PRES) - 1))
        p = (preset_data if isinstance(preset_data, dict) else PRES[self.preset_index])
        self.preset_name = str(preset_name or p.get("name") or "classic")
        self.target_fps = target_fps
        self.quality = 0
        self.fps = target_fps
        self.paused = False
        self.t = 0.0
        self.show_help = False

        settings = settings or {}
        self.speed = cl(float(settings.get("speed", p["speed"])), 0.1, 4.0)
        self.wind = cl(float(settings.get("wind", p["wind"])), -10.0, 10.0)
        self.snowlv = cl(float(settings.get("snow", p["snow"])), 0.0, 10.0)
        self.firelv = cl(float(settings.get("fire", p["fire"])), 0.0, 3.0)
        self.flylv = cl(float(settings.get("flies", p["flies"])), 0.0, 3.0)
        self.glowon = bool(settings.get("glow", p["glow"]))
        self.swayon = bool(settings.get("sway", p.get("sway", True)))
        self.snow_on = bool(settings.get("snow_on", True))
        self.snow_direction = nd(settings.get("snow_direction", "right"))
        fr = str(settings.get("forest") or p.get("forest", "dense")).lower()
        self.forest = "legacy" if fr == "legacy" else "dense"
        ly = str(settings.get("layout") or "reference").lower()
        self.layout = "random" if ly == "random" else "reference"
        ft = str(settings.get("forest_type") or "matched").lower()
        self.forest_type = ft if ft in FTYPES else "matched"
        self.cabin_on = ty(settings.get("cabin", True), True)
        self.cabin_style = str(settings.get("cabin_style") or "classic").lower()
        if self.cabin_style not in CSTYLES:
            self.cabin_style = "classic"
        self.festive_on = ty(settings.get("festive", False), False)
        self.aurora_on = ty(settings.get("aurora", True), True)
        self.meteors_on = ty(settings.get("meteors", True), True)
        self.paused = bool(settings.get("paused", False))
        self.accumulate = ty(settings.get("accumulate", True), True)
        self.cabin_bounds = None
        self.cabin_cells = set()
        self.cabin_overlay = None
        self._painting_cabin = False
        self.owl_pos = None
        self.owl_phase = random.uniform(0.0, 10.0)
        self.meteors = []
        self.meteor_timer = random.uniform(2.0, 5.0)
        self.gust = 1.0
        self.snow_dir_phase = ((self.seed * 0.6180339887498949) % math.tau)
        self.snow_drift = self._dr()
        self.handoffs = []
        self.snow_handoff = False
        self.motes = []
        self.stars = []
        self.cover = {}
        self.cover_build = 0.0
        self.cover_melt = 0.0
        self.hint_until = (time.monotonic() + (7.0 if chrome else 6.0)
                           if show_hint else 0.0)

        self.atlas = atl(self.W, self.H)
        self.cw = self.atlas.cw
        self.cellW = self.cw          # two names, sorry
        self.ch = self.atlas.ch
        self.cols = max(24, int(math.ceil(self.W / self.cw)))
        self.rows = max(12, int(math.ceil(self.H / self.ch)))
        self._b()

    def _p(self, y, x, ch, col):
        # the only cell writer
        if 0 <= y < self.rows and 0 <= x < self.cols:
            if self._painting_tree is None and self.owners[y][x] is not None:
                self.blocked.add((x, y))
            if self._painting_cabin:
                self.cabin_cells.add((x, y))
                self.owners[y][x] = None
            self.chars[y][x] = ch
            self.colors[y][x] = col
            if self._painting_tree is not None:
                self.owners[y][x] = self._painting_tree

    def _b(self):
        r, c = self.rows, self.cols
        self.chars = [[None] * c for _ in range(r)]
        self.colors = [[None] * c for _ in range(r)]
        self.owners = [[None] * c for _ in range(r)]
        self.blocked = set()
        self._painting_tree = None
        br = 1 if self.chrome else 0
        gs = 0.12 if self.forest != "legacy" else 0.23
        self.ground_rows = max(4, int((r - br) * gs))
        self.ground_top = max(6, r - br - self.ground_rows)
        self.fire_x = int(c * 0.5)
        self.fire_y = self.ground_top - 1
        self.tree_tops = [self.ground_top] * c
        self.cabin_cx_frac = 0.735
        # moon right of centre, clear of the fire
        if self.layout == "reference":
            self.moon_pos = (int(c * 0.885), max(7, int(self.ground_top * 0.24)))
        else:
            self.moon_pos = (int(c * 0.66), max(7, int(self.ground_top * 0.16)))

        ts = self._trs()
        for t in ts:
            self._tr(t)
        self._painting_tree = None
        self.cabin_window = None
        self.cabin_chimney = None
        self._dim()

        self._gnd()
        if self.cabin_on:
            self._cb()
        self._md()
        self._sk()                     # stars, after the trees

        # cells per tree, so each can bend
        for t in ts:
            t["cells"] = []
        for y in range(r):
            for x in range(c):
                o = self.owners[y][x]
                ch = self.chars[y][x]
                if o is None or ch is None or (x, y) in self.blocked:
                    continue
                o["cells"].append((x, y, ch, self.colors[y][x]))

        # bake only while the pixel budget allows, biggest first
        pd = max(20, self.cw * 8)
        bg = int(cl(2_400_000 * self.W * self.H / (1440 * 1080), 700_000, 6_000_000))
        mv = []
        us = 0
        cd = sorted(
            (t for t in ts if t["cells"] and t.get("depth", 0) >= 1),
            key=lambda t: (-t.get("depth", 0),
                           -(t["half"] * max(1, t["canopy_base"] - t["apex"]))))
        for t in cd:
            cs = t["cells"]
            mnx = min(q[0] for q in cs)
            mxx = max(q[0] for q in cs)
            mny = min(q[1] for q in cs)
            mxy = max(q[1] for q in cs)
            t["edge_clip_left"] = mnx <= 0
            t["edge_clip_right"] = mxx >= self.cols - 1
            la = (((mxx - mnx + 1) * self.cw + pd * 2) * (mxy - mny + 1) * self.ch)
            if mv and us + la > bg:
                continue
            mv.append(t)
            us += la
        self.sway_cells = {(x, y) for t in mv for x, y, _q, _c in t["cells"]}
        self._bs(self.sway_cells)
        self._tl(mv)
        self._cov()

        self.snow = [flk(c, r, spread=True) for _ in range(self._ns())]
        self.embers = [emb(self.fire_x, self.fire_y) for _ in range(max(6, c // 22))]
        self.smoke = [smk(self.fire_x, self.fire_y) for _ in range(max(10, c // 12))]
        self._fire_dims = None
        self.heat_grid = []
        self.display_heat = []
        self.fire_acc = 0.0
        self._ng()
        top, bot = r * 0.30, max(r * 0.31, self.ground_top - 2)
        self.flies = [fly(c, top, bot) for _ in range(self._nf())]
        self._cl()
        self._os(ts)
        self.land_y = min(self.rows - 2, self.ground_top + max(1, self.ground_rows // 3))
        self._pcv()

    def _trs(self):
        if self.layout == "reference" and self.forest != "legacy":
            return self._rf()
        if self.forest != "legacy":
            return self._df()
        g = self.rng
        ts = []

        # old layout, kept for --forest legacy
        fn = max(10, int(self.cols * 0.10))
        for i in range(fn):
            h = g.randint(2, 4)
            ap = int(g.uniform(0.38, 0.56) * self.ground_top)
            x = int((i + g.uniform(0.05, 0.95)) * self.cols / fn)
            ts.append(self._mt(x, ap, h, "tree_far_bright", 0.30, depth=0))

        for sl in (0.07, 0.16, 0.25, 0.34, 0.43, 0.52, 0.61, 0.70, 0.79, 0.88, 0.96):
            x = int(self.cols * sl + g.randint(-3, 3))
            if abs(x - self.fire_x) < self.cols * 0.065:
                continue
            h = g.randint(4, 7)
            ap = int(g.uniform(0.22, 0.42) * self.ground_top)
            ts.append(self._mt(x, ap, h, "tree_bright", 0.62, depth=1))

        for sl in (0.03, 0.13, 0.21, 0.30, 0.38, 0.62, 0.72, 0.82, 0.92):
            x = int(self.cols * sl + g.randint(-3, 3))
            if abs(x - self.fire_x) < self.cols * 0.09:
                continue
            h = g.randint(3, 5)
            ap = int(g.uniform(0.30, 0.46) * self.ground_top)
            ts.append(self._mt(x, ap, h, "tree_bright", 0.45, depth=1))

        for sl in (0.012, 0.115, 0.235, 0.765, 0.885, 0.988):
            h = max(6, int(self.cols * g.uniform(0.052, 0.074)))
            ap = int(g.uniform(0.015, 0.10) * self.ground_top)
            x = int(self.cols * sl + g.randint(-2, 2))
            ts.append(self._mt(x, ap, h, "tree_near_bright", 1.0, depth=2))

        for t in ts:
            sp = max(self.ground_top - t["apex"], 1)
            sl2 = sp / max(t["half"], 1)
            for dx in range(-t["half"], t["half"] + 1):
                x = t["x"] + dx
                if 0 <= x < self.cols:
                    rw = t["apex"] + int(abs(dx) * sl2)
                    if rw < self.tree_tops[x]:
                        self.tree_tops[x] = rw
        return ts

    def _rf(self):
        # hand tuned, this is the one that looks right
        # (x, apex_frac, half_frac, tiers, clear, phase)
        nr = (
            (0.090, 0.233, 0.086, 17, 0.05, 0.37),
            (0.174, 0.256, 0.080, 16, 0.04, 0.61),
            (0.264, 0.273, 0.086, 17, 0.05, 0.83),
            (0.361, 0.222, 0.104, 20, 0.03, 0.26),
            (0.458, 0.210, 0.110, 21, 0.03, 0.52),
            (0.562, 0.227, 0.104, 20, 0.04, 0.78),
            (0.667, 0.290, 0.084, 16, 0.05, 0.09),
            (0.771, 0.256, 0.094, 18, 0.04, 0.44),
            (0.882, 0.250, 0.088, 17, 0.05, 0.69),
            (0.986, 0.273, 0.078, 16, 0.04, 0.91),
            (0.014, 0.258, 0.078, 18, 0.04, 0.12),
            (-0.010, 0.000, 0.100, 18, 0.03, 0.02),
            (1.010, 0.000, 0.100, 18, 0.03, 0.22),
        )
        md = (
            (0.140, 0.120, 0.058, 13, 0.04, 0.38),
            (0.340, 0.110, 0.060, 14, 0.04, 0.82),
            (0.540, 0.100, 0.062, 14, 0.04, 0.05),
            (0.740, 0.095, 0.060, 14, 0.04, 0.49),
            (0.940, 0.100, 0.060, 14, 0.04, 0.93),
            (0.050, 0.285, 0.062, 14, 0.05, 0.21),
            (0.220, 0.310, 0.060, 14, 0.05, 0.71),
            (0.312, 0.292, 0.064, 15, 0.04, 0.94),
            (0.410, 0.300, 0.060, 15, 0.05, 0.17),
            (0.512, 0.285, 0.064, 15, 0.04, 0.42),
            (0.615, 0.305, 0.058, 14, 0.05, 0.66),
            (0.825, 0.310, 0.056, 13, 0.05, 0.07),
            (0.930, 0.300, 0.058, 14, 0.05, 0.33),
        )
        fr = (
            (0.020, 0.360, 0.042, 11, 0.05, 0.58),
            (0.195, 0.370, 0.042, 11, 0.05, 0.03),
            (0.290, 0.355, 0.045, 11, 0.05, 0.28),
            (0.385, 0.375, 0.040, 10, 0.05, 0.51),
            (0.480, 0.360, 0.044, 11, 0.05, 0.74),
            (0.670, 0.365, 0.042, 11, 0.05, 0.19),
            (0.765, 0.380, 0.040, 10, 0.05, 0.41),
            (0.955, 0.385, 0.038, 10, 0.05, 0.86),
        )

        def tr(x, ap, hf, ti, clr, ph, dp, idx=-1):
            hero = dp == 2 and abs(x - 0.458) < 0.001
            ar = max(0, int(round(self.ground_top * ap)))
            hw = max(2, int(round(self.cols * hf)))
            h = max(4, self.ground_top - ar)
            # squeeze anything over the cabin
            if self.cabin_on and dp >= 1 and not hero:
                ds = abs(x - self.cabin_cx_frac)
                if dp == 2:
                    sk = 0.45 if ds < 0.115 else 0.75 if ds < 0.190 else 1.0
                else:
                    sk = 0.72 if ds < 0.100 else 1.0
                if sk < 1.0:
                    hw = max(2, int(round(hw * sk)))
                    ar += int(round((self.ground_top - ar) * (1 - sk) * 0.5))
                    h = max(4, self.ground_top - ar)
            sz = cl((self.ground_top - ar) / max(1, self.ground_top), 0.15, 1.0)
            tk = 3 if dp >= 2 else (2 if dp == 1 else 1)
            br = "tree_bright" if dp >= 1 else "tree_far_bright"
            pk = self._ps(self.rng)
            sp = pk if pk is not None else "spruce"
            # every 4th near tree bare, wildwood only
            ba = self.forest_type == "wildwood" and dp == 2 and not hero and idx % 4 == 1
            if ba:
                sp = "bare"
            bu = not ba
            if self.forest_type != "matched" and bu:
                ti = max(5, int(round(ti * BUSH_PROF.get(sp, BUSH_PROF["spruce"])["tier_mul"])))
            return {
                "x": int(round(self.cols * x)), "apex": ar, "half": hw,
                "bright": br, "detail": 1.0, "species": sp, "tiers": ti,
                "trunk": 5 if hero else tk, "lean": 0.0, "depth": dp, "rich": hero,
                "canopy_base": self.ground_top - max(2, int(h * clr)),
                "taper": 0.85, "bushy": bu, "frost": 0.0 if ba else 0.34,
                "tier_phase": ph, "cells": [],
                "sway_phase": (ph * math.tau) % math.tau,
                "sway_speed": 1.25 - 0.35 * sz,
                "sway_amp": (4.8 - 2.2 * sz) * (0.55 if dp == 1 else 1.0),
            }

        ts = []
        for s in fr:
            ts.append(tr(*s, dp=0))
        for s in md:
            ts.append(tr(*s, dp=1))
        for i, s in enumerate(nr):
            ts.append(tr(*s, dp=2, idx=i))
        ts.sort(key=lambda q: q["depth"])
        return ts

    def _df(self):
        g = self.rng
        ts = []
        c = self.cols
        fi = self.fire_x
        gr = self.ground_top

        def ad(x, lo, hi, hlo, hhi, dp):
            if abs(x - fi) < c * 0.030 and dp < 2:
                return
            h = max(2, int(c * g.uniform(hlo, hhi)))
            ap = int(gr * g.uniform(lo, hi))
            ts.append(self._mt(x, ap, h, "tree_bright", 1.0, depth=dp, bushy=True))

        # two heroes round the fire, rings outward
        hero = int(c * 0.40)
        ad(hero, 0.00, 0.03, 0.170, 0.210, 2)
        ad(int(c * 0.50), 0.00, 0.03, 0.170, 0.210, 2)
        nr = max(3, int(round(c / 19.0)))
        for i in range(nr):
            x = int((i + 0.5 + g.uniform(-0.22, 0.22)) * c / nr)
            if abs(x - hero) < c * 0.10:
                x += int(c * (0.14 if x >= hero else -0.14))
            ad(x, 0.02, 0.14, 0.130, 0.190, 2)
        ad(int(c * 0.02), 0.02, 0.08, 0.140, 0.190, 2)
        ad(int(c * 0.98), 0.04, 0.10, 0.130, 0.185, 2)

        hi = max(4, int(c * 0.07))
        for i in range(hi):
            ad(int((i + g.uniform(0.10, 0.90)) * c / hi), 0.00, 0.10, 0.080, 0.125, 1)

        se = max(4, int(round(c / 21.0)))
        for i in range(se):
            ad(int((i + 0.5 + g.uniform(-0.30, 0.30)) * c / se), 0.10, 0.24, 0.075, 0.110, 2)

        mn = max(12, int(c * 0.15))
        for i in range(mn):
            ad(int((i + g.uniform(0.10, 0.90)) * c / mn), 0.18, 0.38, 0.045, 0.075, 1)

        fn = max(14, int(c * 0.17))
        for i in range(fn):
            ad(int((i + g.uniform(0.10, 0.90)) * c / fn), 0.26, 0.48, 0.028, 0.050, 0)
        ts.sort(key=lambda q: q["depth"])
        return ts

    def _ps(self, g):
        # matched = let _mt decide
        t = self.forest_type
        if t == "mixed":
            nm, pb = ("spruce", "fir", "pine"), (0.38, 0.34, 0.28)
        elif t == "alpine":
            nm, pb = ("fir", "spruce", "pine"), (0.55, 0.30, 0.15)
        elif t == "wildwood":
            nm, pb = ("pine", "fir", "spruce"), (0.42, 0.30, 0.28)
        else:
            return None
        return g.choices(nm, weights=pb)[0]

    def _mt(self, x, ap, hf, br, dt, dp=1, bushy=False):
        g = self.rng
        ap = max(0, ap)
        h = max(4, self.ground_top - ap)
        pk = self._ps(g)
        if dt > 0.8 and not bushy:
            bc = 0.08 if self.forest_type == "wildwood" else 0.04
            if pk is not None:
                sp = "bare" if g.random() < bc else pk
            else:
                sp = ("bare" if g.random() < bc
                      else g.choices(("pine", "spruce", "fir"), weights=(0.40, 0.34, 0.26))[0])
        elif pk is not None:
            sp = pk
        else:
            sp = g.choices(("pine", "spruce", "fir"), weights=(0.45, 0.30, 0.25))[0]
        # tiers = branch rows
        if bushy:
            ti = cl(int(h / 3.6), 5, 16)
            ti = int(round(ti * g.uniform(0.86, 1.14)))
            if self.forest_type != "matched":
                pr = BUSH_PROF.get(sp, BUSH_PROF["spruce"])
                ti = int(round(ti * pr["tier_mul"]))
            ti = cl(ti, 5, 16)
        elif sp == "spruce":
            ti = cl(int(h / 3.8), 4, 11)
        elif sp == "fir":
            ti = cl(int(h / 5.2), 3, 9)
        else:
            ti = cl(int(h / 6.2), 3, 7)
        if not bushy:
            ti = max(3, int(round(ti * (0.72 + 0.28 * dt))))
            ti = cl(ti, 3, 6 if dp <= 0 else (8 if dp == 1 else 10))
        if bushy:
            tk = 3 if dp >= 2 else 2
        else:
            tk = 1 if dt < 0.5 else (2 if dt < 0.9 else g.choice((3, 3, 4)))
        cb = self.ground_top
        if bushy:
            cb -= max(2, int(h * g.uniform(0.02, 0.07)))
        elif dp >= 1 and dt > 0.55 and g.random() < 0.42:
            cb -= max(2, int(h * g.uniform(0.08, 0.17)))
        tp = {"pine": 1.18, "spruce": 0.85, "fir": 1.02, "bare": 1.0}[sp]
        sz = cl((self.ground_top - ap) / max(1, self.ground_top), 0.15, 1.0)
        return {
            "x": x, "apex": ap, "half": hf, "bright": br, "detail": dt,
            "species": sp, "tiers": ti, "trunk": tk,
            "lean": (g.uniform(-2.0, 2.0) if bushy else g.uniform(-0.9, 0.9) * dt),
            "depth": dp, "canopy_base": cb, "taper": tp, "bushy": bushy,
            "frost": 0.34 if bushy else 0.0, "tier_phase": g.uniform(0.0, 1.0),
            "cells": [], "sway_phase": g.uniform(0.0, math.tau),
            "sway_speed": g.uniform(0.85, 1.20) * (1.35 - 0.45 * sz),
            "sway_amp": (g.uniform(0.82, 1.18) * (4.8 - 2.2 * sz)
                         * (0.55 if dp == 1 else 1.0)),
        }

    def _tr(self, t):
        self._painting_tree = t
        if t.get("bushy"):
            self._bu(t)
        elif t["species"] == "bare":
            self._ba(t)
        else:
            self._co(t)
        self._tk(t)
        self._painting_tree = None

    def _bu(self, t):
        # bushy = almost all snow, no dark inside
        g = self.rng
        ap = t["apex"]
        bs = t.get("canopy_base", self.ground_top)
        h = max(4, bs - ap)
        hw = max(2, t["half"])
        ti = max(5, t["tiers"])
        dp = t.get("depth", 1)
        rich = bool(t.get("rich", False))
        if self.forest_type != "matched":
            pr = BUSH_PROF.get(t.get("species", "spruce"), BUSH_PROF["spruce"])
        else:
            pr = BUSH_PROF["spruce"]
        if dp >= 2:
            cBody, cMid, cLit, cSnow = ("tree_near_mid", "tree", "tree_bright", "snow")
            clumps = "*#"
        elif dp == 1:
            cBody, cMid, cLit, cSnow = ("tree_dim", "tree_near_mid", "tree", "snow_mid")
            clumps = "*#+"
        else:
            cBody, cMid, cLit, cSnow = ("tree_far_dim", "tree_far",
                                        "tree_far_bright", "snow_far")
            clumps = "*.'+"

        jit_ = [g.uniform(-0.18, 0.18) for _ in range(ti)]
        ph = t.get("tier_phase", 0.0)
        for y in range(max(0, ap), bs):
            f = (y - ap) / h
            tt = f * ti + ph
            tr2 = int(tt) % ti
            lc = tt - int(tt)
            pf = 0.12 + 0.88 * f
            w2 = int(round(hw * pf * pr["width"] * (1.0 + jit_[tr2] * pr["jitter"])))
            w2 = max(1, w2)
            cx = t["x"] + int(round(t["lean"] * f * f))

            # trunk hint so it reads as a tree
            if 0 <= cx < self.cols and y % 2 == 0:
                self._p(y, cx, g.choice("|/\\"), "bark_dim")

            low = f > 0.84
            mn = lc < (0.74 if low else 0.70)
            un = lc < (0.94 if low else 0.90)
            if not (mn or un):
                continue
            w3 = w2 if mn else max(1, int(w2 * 0.72))
            rg = g.choices(("=", "#", "*"), weights=(0.15, 0.45, 0.40))[0]

            for dx in range(-w3, w3 + 1):
                x = cx + dx
                if x < 0 or x >= self.cols:
                    continue
                edge = abs(dx) >= w3
                if mn:
                    if g.random() < pr["gap"]:
                        continue
                    # light from the fire, left edge brighter
                    if edge and dx < 0:
                        ch, col = g.choice(clumps), cSnow
                    elif edge:
                        if g.random() < 0.60:
                            ch, col = g.choice(clumps), cSnow
                        else:
                            ch = EDG[1]
                            col = cLit
                    elif g.random() < (0.52 if rich else 0.42) * pr["fill"]:
                        ch, col = g.choice(clumps), cSnow
                    elif g.random() < 0.08:
                        ch = g.choice("Am")
                        col = cBody
                    else:
                        ch, col = rg, cSnow
                else:
                    if g.random() < 0.52:
                        continue
                    ch = g.choice("AAmm")
                    col = cBody if g.random() < 0.80 else cMid
                self._p(y, x, ch, col)

            if mn:
                # snow sitting on the row above
                for _ in range(g.randint(0, 4 if rich else 3)):
                    at = cx + g.randint(-max(1, w3), max(1, w3))
                    self._p(y - 1, at, g.choice(clumps), cSnow)
                if g.random() < (0.30 if rich else 0.25):
                    at = cx + g.randint(-max(1, w3), 1)
                    ct = g.randint(4, 6) if rich else g.randint(3, 4)
                    for k in range(ct):
                        if g.random() < 0.15:
                            continue
                        self._p(y, at + k, g.choice("*#"), cSnow)
                # drooping branches
                if g.random() < 0.45:
                    sd = -1 if g.random() < 0.5 else 1
                    rc = g.randint(2, 6)
                    for st in range(1, rc + 1):
                        ox = cx + sd * (w3 + st)
                        ch = g.choice("-=*")
                        col = cSnow if st < rc - 1 else cMid
                        self._p(y, ox, ch, col)
                if g.random() < (0.30 if rich else 0.18):
                    sd = -1 if g.random() < 0.5 else 1
                    sts = g.randint(max(3, w3 // 2), w3 + (6 if rich else 4))
                    for st in range(1, sts):
                        ox = cx + sd * st
                        oy = y + st // 3
                        if st > sts * 0.55:
                            ch, col = g.choice(clumps), cSnow
                        else:
                            ch = "\\" if sd > 0 else "/"
                            col = cMid
                        self._p(oy, ox, ch, col)
                for sd in (-1, 1):
                    if g.random() < 0.30:
                        continue
                    sts = g.randint(1, 3)
                    for st in range(1, sts + 1):
                        ox = cx + sd * (w3 + st)
                        oy = y + st
                        if st == sts:
                            ch, col = g.choice(clumps), cSnow
                        else:
                            ch, col = g.choice("/\\_"), cMid
                        self._p(oy, ox, ch, col)
                    if rich and g.random() < 0.55:
                        ox = cx + sd * (w3 + sts + 1)
                        self._p(y + sts, ox, g.choice("*#"), cSnow)

    def _co(self, tr_):
        # triangle tree, bright edges
        g = self.rng
        ap = tr_["apex"]
        hw = max(2, tr_["half"])
        bs = tr_.get("canopy_base", self.ground_top)
        h = max(3, bs - ap)
        tp = tr_.get("taper", 1.0)
        ti = tr_["tiers"]
        dp = tr_.get("depth", 1)
        bushy = tr_.get("bushy", False)
        fr = tr_.get("frost", 0.0)
        ac = 0.52 if bushy else 0.86
        ek = tr_["bright"]
        if dp >= 2:
            bk, mk, sk = ("tree", "tree_near_mid", "snow")
        elif dp == 1:
            bk, mk, sk = ("tree_dim", "tree", "snow_mid")
        else:
            bk, mk, sk = ("tree_far_dim", "tree_far", "snow_far")

        for y in range(ap, bs):
            f = (y - ap) / h
            tt = f * ti
            tr2 = min(ti - 1, int(tt))
            lc = tt - tr2
            w2 = int(round(hw * (0.18 + 0.82 * f ** tp) * (0.55 + 0.45 * lc)))
            if dp >= 1 and w2 > 2:
                w2 = max(1, w2 + g.choice((-1, 0, 0, 0, 1)))
            cx = tr_["x"] + int(round(tr_["lean"] * f * f))
            if w2 < 1:
                self._p(y, cx, g.choice(TSNOW), sk)
                continue

            for dx in range(-w2, w2 + 1):
                x = cx + dx
                if x < 0 or x >= self.cols:
                    continue
                edge = abs(dx) == w2
                if edge:
                    ch = EDG[0] if dx < 0 else EDG[1]
                    col = ek
                    if g.random() < (0.22 if bushy else 0.05):
                        ch, col = g.choice(TSNOW), sk
                else:
                    ch = g.choice(FOL)
                    col = bk
                    if g.random() < (0.35 if dp == 1 else (0.24 if dp >= 2 else 0.20)):
                        col = mk

                if lc > ac and (bushy or dp >= 2 or tr2 % 2 == 0):
                    arm = max(1, int(w2 * (0.26 if bushy else 0.20)))
                    if abs(dx) >= w2 - arm:
                        ch = g.choice(BRNCH)
                        col = mk
                        if bushy and g.random() < 0.30:
                            col = sk
                        if abs(dx) >= w2 - 1:
                            col = ek
                            if g.random() < 0.50:
                                ch = g.choice(TSNOW)
                                col = sk
                elif lc < 0.10 and abs(dx) > w2 * 0.65:
                    if g.random() < (0.24 if bushy else 0.14):
                        ch = g.choice(TSNOW)
                        col = sk
                if fr and g.random() < fr * 0.55:
                    ch, col = g.choice(TSNOW), sk
                self._p(y, x, ch, col)

            if dp > 0 and lc > ac and w2 >= 2:
                for sd in (-1, 1):
                    if g.random() > (0.94 if bushy else 0.82):
                        continue
                    sts = 3 if bushy and w2 > 5 else 2 if w2 > 5 else 1
                    for st in range(1, sts + 1):
                        ox = cx + sd * (w2 + st)
                        ch = g.choice("_-~")
                        col = mk
                        if st == sts and g.random() < (0.55 if bushy else 0.34):
                            ch, col = g.choice(TSNOW), sk
                        self._p(y, ox, ch, col)

    def _ba(self, tr_):
        # no needles, trunk and limbs
        g = self.rng
        ap, bs = tr_["apex"], self.ground_top
        h = max(3, bs - ap)
        cx = tr_["x"]
        dp = tr_.get("depth", 1)
        bkk = "bark_light" if dp >= 1 else "tree_far"
        dmk = "bark" if dp >= 1 else "tree_far_dim"
        snk = "snow" if dp >= 2 else "snow_mid"
        for y in range(ap, bs):
            f = (y - ap) / h
            x = cx + int(round(tr_["lean"] * f * f))
            self._p(y, x, "|" if f < 0.9 else "I", dmk)
            if dp >= 2 and f > 0.72:
                self._p(y, x - 1, "(", dmk)
                self._p(y, x + 1, ")", dmk)

        lv = 3 + int(tr_["detail"] * 4)
        for i in range(lv):
            f = 0.14 + 0.70 * (i / max(1, lv - 1))
            y = ap + int(h * f)
            sd = 1 if i % 2 == 0 else -1
            sp = max(2, int(tr_["half"] * (1.05 - 0.72 * f)))
            for j in range(1, sp + 1):
                bx = cx + sd * j
                by = y - int(j * 0.50)
                if by < 0:
                    break
                self._p(by, bx, "/" if sd < 0 else "\\", bkk if j < sp * 0.66 else dmk)
                if j % 3 == 0:
                    self._p(by - 1, bx, g.choice(TSNOW), snk)
                if j > sp * 0.45 and g.random() < 0.30:
                    self._p(by + 1, bx + sd, g.choice("/\\"), dmk)

    def _tk(self, t):
        bs = self.ground_top
        h = max(3, bs - t["apex"])
        dp = t.get("depth", 1)
        cb = t.get("canopy_base", bs)
        if cb < bs:
            st = cb
        else:
            st = bs - max(3, int(h * (0.30 if dp >= 2 else 0.22)))
        fu = max(3, bs - t["apex"])
        fcb = (cb - t["apex"]) / fu
        cx = t["x"] + int(round(t["lean"] * fcb * fcb))
        w = max(1, t["trunk"])
        for y in range(st, bs):
            f = (y - st) / max(1, bs - st)
            for k in range(-(w // 2), w - w // 2):
                ch = "|" if abs(k) < 1 else ":"
                if dp <= 0:
                    col = "tree_far_dim"
                elif dp == 1:
                    col = "bark" if f < 0.65 else "bark_light"
                else:
                    col = "bark_light" if f > 0.55 else "bark"
                if f > 0.94:
                    ch = "I"
                self._p(y, cx + k, ch, col)
            if f > 0.90 and y % 2 == 0:
                self._p(y, cx - w, "(", "bark_light")
                self._p(y, cx + w, ")", "bark_light")
            elif f > 0.60 and w > 1 and y % 5 == 0:
                self._p(y, cx - w, "(", "bark")
        if t.get("rich"):
            for k in range(1, 4):
                self._p(bs - 1, cx - w - k, "/", "bark_light")
                self._p(bs - 1, cx + w + k, "\\", "bark_light")

    def _dim(self):
        # knock down what sits behind the fire
        g = self.rng
        fx, fy = self.fire_x, self.fire_y
        for y in range(max(0, fy - 13), fy):
            for x in range(max(0, fx - 9), min(self.cols, fx + 10)):
                d = math.hypot((x - fx) / 7.5, (y - fy) / 11.0)
                if d < 1.0 and self.chars[y][x] and g.random() < (1.0 - d):
                    self.colors[y][x] = "tree_shadow"

    def _gnd(self):
        # ground field, then the firepit on top
        g = self.rng
        r, c = self.rows, self.cols
        br = 1 if self.chrome else 0
        BOTTOM = r - br
        fx, fy = self.fire_x, self.fire_y
        gh = max(1, BOTTOM - self.ground_top)
        wx = 9.0 + self.firelv * 1.8
        wy = 3.0 + self.firelv * 0.35
        mx_ = self.moon_pos[0]
        pst = 7.5 / max(1, gh - 1)

        def fldAt(x, ph):
            # three sines, that is the terrain
            return (math.sin(x * 0.055 + ph + 0.4)
                    + 0.55 * math.sin(x * 0.130 - ph * 0.62 + 1.7)
                    + 0.30 * math.sin(x * 0.270 + ph * 1.35 + 0.5)) / 1.85

        # drifts over the skyline
        for x in range(c):
            if abs(x - fx) <= 8:
                continue
            bk = math.sin(x * 0.045 + 0.7) + 0.5 * math.sin(x * 0.11 - 1.2)
            if bk > 0.55:
                self._p(self.ground_top - 1, x, "_" if bk > 0.95 else "~",
                        "ground_bright" if bk > 0.95 else "ground_crest")

        for y in range(self.ground_top, BOTTOM):
            dp = (y - self.ground_top) / max(1, gh - 1)
            ph = dp * 7.5
            aph = ph - pst
            for x in range(c):
                f = fldAt(x, ph)
                ab = fldAt(x, aph)
                ch = None
                tn = "ground"

                # crest where this row stands over the one above
                if y == self.ground_top:
                    ch = "_" if f > -0.15 else "~"
                    tn = "ground_bright" if f > 0.40 else "ground_crest"
                elif f > 0.24 >= ab:
                    ch = "_" if f > 0.50 else "~"
                    tn = "ground_bright" if dp < 0.55 else "ground_crest"
                elif f > -0.06 >= ab:
                    ch, tn = "-", "snow_mid"
                elif f > 0.24:
                    ch = "-"
                    tn = "ground_crest" if dp < 0.55 else "snow_far"
                elif f > -0.06:
                    ch, tn = "~", "snow_mid" if dp < 0.42 else "ground"
                elif f > -0.40:
                    ch, tn = "=", "ground"
                elif f > -0.68:
                    ch, tn = ".", "ground_dim"
                else:
                    if self.forest == "legacy" and dp > 0.58 and (x + y) % 3:
                        continue
                    ch, tn = ".", "tree_shadow"

                # moon sheen up top
                if (dp < 0.55 and ch is not None and f > 0.02
                        and abs(x - mx_) < c * 0.14 and g.random() < 0.32):
                    tn = "ground_moon"

                if ch is not None and f > 0.22 and g.random() < 0.015:
                    ch, tn = "'", "ground_bright"

                if self.forest != "legacy":
                    if ch is None:
                        if g.random() < 0.12:
                            continue
                        ch = g.choice("=-~0")
                    elif ch == ".":
                        ch = g.choice("=-~0")
                    if tn in ("ground", "ground_dim", "tree_shadow"):
                        tn = "ground_crest" if dp < 0.55 else "snow_mid"

                # warmth, elliptical
                d = math.hypot((x - fx) / wx, (y - fy) / wy)
                if d < 1.0:
                    ht = 1.0 - d
                    if ch is None:
                        ch = "-" if ht > 0.30 else "."
                    elif ch not in "_-~":
                        ch = "-"
                    if ht > 0.62:
                        tn = "ground_warm_hot"
                    elif ht > 0.30:
                        tn = "ground_warm"
                    else:
                        tn = "ground_warm_deep"
                if ch is not None:
                    self._p(y, x, ch, tn)

        # near lip
        lp = BOTTOM - 2
        for x in range(c):
            cv = (math.sin(x * 0.034 + 2.1) + 0.45 * math.sin(x * 0.083 - 0.7)) / 1.45
            if cv > 0.02:
                y = lp - (1 if cv > 0.62 else 0)
                self._p(y, x, "_" if cv > 0.42 else "~",
                        "ground_crest" if cv < 0.70 else "ground_bright")

        # firepit
        for dx in range(-6, 7):
            if abs(dx) >= 4:
                ch = g.choice("oO0")
                col = "stone" if abs(dx) <= 5 else "stone_dim"
                self._p(fy, fx + dx, ch, col)
                if g.random() < 0.55:
                    self._p(fy + 1, fx + dx, g.choice("o.'"), "stone_dim")
        for dx in range(-4, 5):
            if g.random() < 0.85:
                self._p(fy, fx + dx, g.choice("=-_~"), "bark_light" if abs(dx) < 3 else "bark")
        for dx in range(-3, 4):
            if g.random() < 0.65:
                self._p(fy + 1, fx + dx, g.choice("=_-."), "bark")
        self._p(fy, fx - 4, "/", "bark_light")
        self._p(fy, fx + 4, "\\", "bark_light")
        for dx in range(-2, 3):
            self._p(fy, fx + dx, g.choice("*+o"), "ember_hot" if dx == 0 else "ember")

    def _cb(self):
        g = self.rng
        c, gr = self.cols, self.ground_top
        cx = int(c * self.cabin_cx_frac)
        st = self.cabin_style
        self.cabin_cells = set()
        self._painting_cabin = True
        if st == "a-frame":
            hw = max(9, int(round(c * 0.095)))
            wallH = max(3, int(round(gr * 0.070)))
            roofH = min(max(9, int(round(gr * 0.280))), max(4, gr - wallH - 3))
            rc = 0.94
        elif st == "barn":
            hw = max(11, int(round(c * 0.122)))
            wallH = max(7, int(round(gr * 0.190)))
            roofH = max(4, int(round(wallH * 0.55)))
            rc = 1.55
        else:
            hw = max(10, int(round(c * 0.112)))
            wallH = max(5, int(round(gr * 0.130)))
            roofH = max(4, int(round(wallH * 0.85)))
            rc = 1.0
        bs = gr
        wt = bs - wallH
        ap = max(1, wt - roofH)
        rhf = hw + (3 if st == "a-frame" else 4)

        shade = lambda lit: ("bark_light" if lit > 0.82 else "bark_mid" if lit > 0.56
                             else "bark" if lit > 0.32 else "bark_dim"
                             if lit > 0.12 else "bark_shadow")

        # roof, snow up top and down both slopes
        sr = max(1, roofH // 2)
        for i in range(roofH):
            y = ap + i
            t = (i + 1) / roofH
            sp = max(1, int(round(rhf * (t ** rc))))
            for dx in range(-sp, sp + 1):
                x = cx + dx
                if not (0 <= x < c):
                    continue
                edge = abs(dx) >= sp - 1
                if i < sr or (i == sr and g.random() < 0.50):
                    ch = "o" if g.random() < 0.72 else g.choice("~_")
                    col = "snow" if g.random() < 0.86 else "snow_mid"
                else:
                    ch = g.choice("%#@&")
                    col = shade(0.46 if dx <= 0 else 0.30)
                    if g.random() < 0.08:
                        ch, col = "_", "snow_mid"
                if i == roofH - 1:
                    ch, col = "=", "bark_mid"
                if edge:
                    ch = "/" if dx < 0 else "\\"
                    col = "snow_mid" if i < roofH - 1 else "bark_light"
                self._p(y, x, ch, col)
        for dx in range(-3, 4):
            self._p(ap - 1, cx + dx, "^" if dx == 0 else "~", "snow")

        # icicles under the eaves
        for x in range(cx - rhf + 1, cx + rhf + 1, 3):
            if abs(x - cx) <= hw or g.random() > 0.55:
                continue
            if not (0 <= x < c):
                continue
            self._p(wt, x, "|", "snow_mid")
            if g.random() < 0.45:
                self._p(wt + 1, x, "v", "snow_mid")

        # log walls, lit from the window
        ws = max(1, bs - wt)
        for y in range(wt, bs + 1):
            rw = y - wt
            v = 1.0 - rw / ws
            for dx in range(-hw, hw + 1):
                x = cx + dx
                if not (0 <= x < c):
                    continue
                hz = 1.0 - (dx / hw if hw else 0.0)
                lit = 0.30 + 0.34 * v + 0.20 * hz + g.uniform(-0.04, 0.04)
                if rw % 3 == 2:
                    ch, col = "-", shade(cl(lit - 0.16, 0, 1))
                else:
                    ch, col = "=", shade(cl(lit, 0, 1))
                    if g.random() < 0.03:
                        ch, col = "o", "bark_light"
                self._p(y, x, ch, col)
            for sd in (-1, 1):
                x = cx + sd * hw
                self._p(y, x + sd, "0", "bark_light" if sd < 0 else "bark_mid")
                if rw % 2 == 0:
                    self._p(y, x + sd * 2, "o", "bark_dim")

        # foundation
        for dx in range(-hw - 2, hw + 3):
            x = cx + dx
            if not (0 <= x < c):
                continue
            ch = g.choice("%#@0") if abs(dx) != hw + 2 else "o"
            col = "stone" if g.random() < 0.30 else "stone_dim"
            self._p(bs + 1, x, ch, col)
        for sd in (-1, 1):
            for k in range(3, 7):
                if g.random() < 0.55:
                    self._p(bs + 1, cx + sd * (hw + k), "~", "snow_mid")

        # door, sized by style
        if st == "a-frame":
            dw = 3
            dh = max(2, min(wallH - 1, int(round(wallH * 0.60)) + 1))
            dx0 = cx - 1
        elif st == "barn":
            dw = 6
            dh = max(4, min(wallH - 1, int(round(wallH * 0.64)) + 1))
            dx0 = cx - 3
        else:
            dw = 4
            dh = max(3, min(wallH - 2, int(round(wallH * 0.55)) + 1))
            dx0 = cx - int(round(hw * 0.34))
        dtp = bs - dh + 1
        for y in range(dtp, bs + 1):
            for k in range(dw):
                if k in (0, dw - 1):
                    ch, col = "|", "bark_dim"
                elif y == dtp and k in (1, 2):
                    ch, col = "+", "ember"
                elif st == "barn" and k in (1, dw - 2):
                    ch, col = "|", "bark_dim"
                elif (y - dtp) % 2 == 1:
                    ch, col = "=", "bark_dim"
                else:
                    ch, col = "#", "bark_dim"
                self._p(y, dx0 + k, ch, col)
            self._p(y, dx0 - 1, "I", "bark_light")
            self._p(y, dx0 + dw, "I", "bark_light")
        for k in range(-1, dw + 1):
            self._p(dtp - 1, dx0 + k, "=", "bark_mid")
        self._p(dtp - 1, dx0 + 1, "~", "snow_mid")
        self._p(dtp + dh // 2, dx0 + dw - 2, "o", "bark_light")
        for k in range(-2, dw + 2):
            x = dx0 + k
            if 0 <= x < c:
                self._p(bs + 1, x, "=", "bark_mid")
        for k in range(-1, dw + 1):
            x = dx0 + k
            if 0 <= x < c:
                self._p(bs + 2, x, "|" if k in (-1, dw) else "=", "bark_dim")

        wx = cx + int(round(hw * 0.50))
        wy = wt + 1
        swx = cx - int(round(hw * 0.80))
        swy = wy + 1

        # hood over the door
        hy = dtp - 2
        if st == "classic":
            hl = max(dx0 - 3, swx + 3)
            hr = min(dx0 + dw + 2, wx - 3)
        elif st == "barn":
            hl = dx0 - 2
            hr = dx0 + dw + 1
        else:
            hl, hr = 1, 0
        if hl <= hr:
            for x in range(hl, hr + 1):
                if x == hl:
                    ch, col = "/", "bark_mid"
                elif x == hr:
                    ch, col = "\\", "bark_mid"
                else:
                    ch, col = "~", "snow"
                self._p(hy, x, ch, col)
                if hl < x < hr and g.random() < 0.35:
                    self._p(hy - 1, x, "~", "snow_mid")
            pk = (hl + hr) // 2
            self._p(hy - 1, pk, "^", "snow")
            for x in (hl, hr):
                for y in range(hy + 1, bs):
                    self._p(y, x, "|", "bark_dim")

        # window, frame and shutters
        for ry in range(2):
            for rx in range(3):
                if rx == 1 and ry == 1:
                    ch, col = "@", "ember_hot"
                elif rx == 1 or ry == 1:
                    ch, col = "+", "ember"
                else:
                    ch, col = "#", "tree_warm"
                self._p(wy + ry, wx + rx, ch, col)
        for ry in range(2):
            self._p(wy + ry, wx - 1, "I", "bark_shadow")
            self._p(wy + ry, wx + 3, "I", "bark_shadow")
            self._p(wy + ry, wx - 2, "[", "bark_dim")
            self._p(wy + ry, wx + 4, "]", "bark_dim")
        for dx in range(-1, 4):
            ch = "~" if dx in (0, 2) else "="
            col = "snow_mid" if ch == "~" else "bark_light"
            self._p(wy - 1, wx + dx, ch, col)
            self._p(wy + 2, wx + dx, "~", "snow_mid")
        self.cabin_window = (wx + 1, wy)

        if st == "classic":
            for rx in range(2):
                self._p(swy, swx + rx, "+", "ember")
            self._p(swy, swx - 1, "I", "bark_shadow")
            self._p(swy, swx + 2, "I", "bark_shadow")
            for rx in range(-1, 3):
                ch = "~" if rx == 0 else "="
                col = "snow_mid" if ch == "~" else "bark_light"
                self._p(swy - 1, swx + rx, ch, col)
                self._p(swy + 1, swx + rx, "~", "snow_mid")

        # bench
        if st != "a-frame":
            by = bs - 1
            for k in range(-1, 5):
                self._p(by, wx + k, "=", "bark_light")
            for k in (-1, 4):
                self._p(bs, wx + k, "|", "bark_dim")
            self._p(by, wx + 3, "o", "ember")

        # lantern
        lx = min(dx0 + dw + 3, wx - 3)
        self._p(dtp + 1, lx, "o", "ember")
        self._p(dtp, lx, "I", "bark_shadow")

        if st == "classic":
            bx = dx0 - 8
            for k, ch in enumerate("(O)"):
                self._p(bs - 1, bx + k, ch, "bark_mid")
            for k, ch in enumerate("|=|"):
                self._p(bs, bx + k, ch, "bark_dim")
            for k in range(3):
                self._p(bs - 2, bx + k, "~", "snow" if k == 1 else "snow_mid")

        # chimney, off centre
        chx = cx + max(2, int(round(hw * 0.10)))
        cht = max(0, ap - 2)
        for k in range(-1, 3):
            self._p(cht + 1, chx + k, "=", "stone_dim")
        for y in range(cht + 2, wt + 1):
            self._p(y, chx, g.choice("#@%"), "stone_dim")
            self._p(y, chx + 1, g.choice("#@%"), "stone" if g.random() < 0.40 else "stone_dim")
        for k in range(-1, 3):
            self._p(cht, chx + k, "^" if k in (0, 1) else "~", "snow")
        self.cabin_chimney = (chx, cht - 1)

        # woodpile
        px = cx + hw + 4
        pr = (("O0", "bark_dim", "bark"), ("0O0", "bark", "bark_mid"),
              ("O0O0", "bark_mid", "bark_light"), ("~0O0~", "snow_mid", None))
        for i, (rw, dk, lt) in enumerate(pr):
            y = bs - i
            for k, ch in enumerate(rw):
                x = px + k
                if not (0 <= x < c):
                    continue
                self._p(y, x, ch, "snow_mid" if lt is None else (lt if k % 2 == 0 else dk))

        # felled log
        lgx = cx - hw - 12
        for i, sp in enumerate((8, 6)):
            y = bs - i
            for k in range(sp):
                x = lgx + i + k
                if not (0 <= x < c):
                    continue
                if k in (0, sp - 1):
                    ch, col = "0", "bark_light"
                else:
                    ch, col = "=", "bark_mid" if i == 0 else "bark"
                self._p(y, x, ch, col)
                if 0 < k < sp - 1 and g.random() < 0.55:
                    self._p(y - 1, x, "~", "snow")

        # stump
        sx = cx - hw - 3
        for y in (bs - 1, bs):
            for k in range(2):
                self._p(y, sx + k, "0" if (k + y) % 2 else "O", "bark_mid")
        self._p(bs - 1, sx, "o", "bark_light")
        self._p(bs - 2, sx, "|", "bark_mid")
        self._p(bs - 3, sx, "|", "bark_mid")
        self._p(bs - 2, sx - 1, "\\", "bark_light")
        for _ in range(5):
            self._p(bs + g.choice((1, 2)), sx + g.randint(-4, 4), g.choice(".'`"), "bark_dim")

        # drifts against the wall
        for dx in range(-hw - 6, hw + 7):
            if abs(dx) <= dw:
                continue
            if g.random() < 0.22:
                self._p(bs + 2, cx + dx, g.choice("_~."), "snow_mid")

        # stones
        for i, dx in enumerate((-5, -9, -13)):
            x = dx0 + dx
            ch = "o" if i % 2 == 0 else "%"
            col = "stone" if ch == "o" else "stone_dim"
            for k in range(2):
                self._p(bs + 2, x + k, ch, col)

        # trim
        if self.festive_on:
            cols = ("ember", "holly_bright", "berry")
            for i, x in enumerate(range(cx - rhf + 1, cx + rhf, 2)):
                if not (0 <= x < c):
                    continue
                self._p(wt, x, "o", cols[i % len(cols)])
                if i % 3 == 1 and x + 1 < c:
                    self._p(wt, x + 1, "-", "bark_dim")
            for x in range(cx - rhf + 2, cx + rhf - 1, 4):
                if abs(x - cx) <= hw or not (0 <= x < c):
                    continue
                self._p(wt + 1, x, "v", "snow_mid")
            wcx = dx0 + dw // 2
            for dx, ch, col in ((-1, "(", "holly"), (0, "@", "berry"), (1, ")", "holly")):
                self._p(dtp + 1, wcx + dx, ch, col)

        self.cabin_bounds = (max(0, cx - hw - 3), max(0, ap - 3), cx + hw + 10, bs + 1)
        self._painting_cabin = False

    def _md(self):
        # specks in the halo ring
        g = self.rng
        cx, cy = self.moon_pos
        for dy in range(-8, 9):
            for dx in range(-8, 9):
                x, y = cx + dx, cy + dy
                if not (0 <= x < self.cols and 0 <= y < self.rows):
                    continue
                if self.chars[y][x] is not None:
                    continue
                d = math.hypot(dx, dy)
                if 5.0 <= d <= 7.2 and g.random() < 0.10:
                    self._p(y, x, g.choice(".'`"), "star_faint")

    def _sk(self):
        # stars after the trees
        g = self.rng
        self.stars = []
        mx_, my_ = self.moon_pos
        for x in range(self.cols):
            lm = max(0, min(self.tree_tops[x] - 1, self.ground_top - 2))
            for y in range(lm):
                if self.chars[y][x] is not None:
                    continue
                if abs(x - mx_) < 5 and abs(y - my_) < 5:
                    continue
                sy = y / max(1, self.ground_top)
                # loose band, more up high
                bd = max(0.0, 1.0 - abs(sy - (0.20 + 0.42 * x / max(1, self.cols - 1))) / 0.18)
                dn = 0.038 + 0.032 * bd + 0.020 * (1.0 - min(1.0, sy))
                if g.random() >= dn:
                    continue
                rl = g.random()
                if rl > 0.986:
                    mg, ch, col = 1.0, g.choice("+*"), "star_feature"
                elif rl > 0.930:
                    mg, ch, col = 0.75, g.choice("+*"), "star"
                elif rl > 0.720:
                    mg, ch, col = 0.50, g.choice(".*'"), "star"
                elif rl > 0.400:
                    mg, ch, col = 0.30, g.choice(".'`"), "star_dim"
                else:
                    mg, ch, col = 0.15, g.choice(".'`"), "star_faint"
                self.stars.append((x, y, ch, col, mg, g.uniform(0.0, math.tau),
                                   g.uniform(0.6, 2.6)))

    def _bs(self, skip=()):
        # static background
        b = self._gd()
        b = self._hz(b)
        self._ha(b)
        self._wglow(b)

        for y in range(self.rows):
            rw = self.chars[y]
            tn = self.colors[y]
            for x in range(self.cols):
                ch = rw[x]
                if ch and (x, y) not in skip:
                    b.paste(self.atlas.sd(tn[x]), (x * self.cw, y * self.ch),
                            self.atlas.mk(ch))

        self.edge_alpha = _vig(self.W, self.H, 96)
        b.paste((0, 0, 0), (0, 0), self.edge_alpha)
        self.base = b
        self._mp()
        self._pg()

    def _cov(self):
        # cabin overlay, glow goes under it
        if not self.cabin_cells:
            self.cabin_overlay = None
            return
        mnx = min(x for x, _y in self.cabin_cells)
        mxx = max(x for x, _y in self.cabin_cells)
        mny = min(y for _x, y in self.cabin_cells)
        mxy = max(y for _x, y in self.cabin_cells)
        w = (mxx - mnx + 1) * self.cw
        h = (mxy - mny + 1) * self.ch
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        for x, y in self.cabin_cells:
            ch = self.chars[y][x]
            col = self.colors[y][x]
            if ch is None or col is None:
                continue
            ov.alpha_composite(self.atlas.sp(ch, col),
                               ((x - mnx) * self.cw, (y - mny) * self.ch))
        self.cabin_overlay = (ov, mnx * self.cw, mny * self.ch)

    def _tl(self, ts):
        # bake each tree to a layer, sliced into bands so sway can shear it
        MAXBANDS = 8
        pd = max(20, self.cw * 8)
        self.tree_layers = []
        for t in ts:
            cs = t.get("cells")
            if not cs:
                continue
            mnx = min(q[0] for q in cs)
            mxx = max(q[0] for q in cs)
            mny = min(q[1] for q in cs)
            mxy = max(q[1] for q in cs)
            w = (mxx - mnx + 1) * self.cw + pd * 2
            h = (mxy - mny + 1) * self.ch
            ly = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            for x, y, ch, col in cs:
                ly.alpha_composite(self.atlas.sp(ch, col),
                                   ((x - mnx) * self.cw + pd, (y - mny) * self.ch))
            lf = mnx * self.cw - pd
            tp = mny * self.ch
            mk = self.edge_alpha.crop((lf, tp, lf + w, tp + h))
            sd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            sd.putalpha(mk)
            ly = Image.alpha_composite(ly, sd)
            rws = mxy - mny + 1
            stp = max(3, int(math.ceil(rws / float(MAXBANDS))))
            bds = []
            for by in range(mny, mxy + 1, stp):
                sp = min(mxy + 1, by + stp)
                bds.append({"img": ly.crop((0, (by - mny) * self.ch, w,
                                            (sp - mny) * self.ch)),
                            "y": by * self.ch, "mid": (by + sp - 1) / 2.0})
            self.tree_layers.append({"tree": t, "img": ly, "bands": bds, "x": lf,
                                     "y": tp, "h": h, "top_row": mny,
                                     "base_row": mxy + 1})

    def _gd(self):
        tp = PAL["sky_top"]
        md = PAL["sky_mid"]
        lw = PAL["sky_low"]
        hz = PAL["sky_horizon"]
        g = Image.new("RGB", (1, self.H))
        px = g.load()
        hr = max(1.0, float(self.ground_top * self.ch))
        for y in range(self.H):
            if y < hr:
                f = y / hr
                if f < 0.45:
                    col = mx(tp, md, f / 0.45)
                elif f < 0.80:
                    col = mx(md, lw, (f - 0.45) / 0.35)
                else:
                    col = mx(lw, hz, (f - 0.80) / 0.20)
            else:
                f = min(1.0, (y - hr) / max(1.0, self.H - hr))
                col = mx((17, 21, 31), (4, 7, 13), f)
            px[0, y] = col
        return g.resize((self.W, self.H))

    def _hz(self, b):
        # diagonal haze, cheap depth
        w, h = 240, 160
        sm = Image.new("RGB", (w, h), (0, 0, 0))
        px = sm.load()
        for y in range(h):
            v = y / (h - 1)
            for x in range(w):
                u = x / (w - 1)
                d = abs(v - (0.20 + 0.52 * u))
                gl = max(0.0, 1.0 - d / 0.17)
                if gl:
                    val = int(16 * gl * gl * (0.8 + 0.2 * math.sin(u * 17 + v * 9)))
                    px[x, y] = (val // 3, val * 2 // 3, val)
        return ImageChops.add(b, sm.resize((self.W, self.H), Image.BICUBIC))

    def _ha(self, b):
        sz = int(cl(min(self.W, self.H) * 0.105, 48, 150))
        cx = self.moon_pos[0] * self.cw + self.cw / 2.0
        cy = self.moon_pos[1] * self.ch + self.ch / 2.0
        for fct, pk in ((5.2, 24), (2.7, 58)):
            w = max(24, int(sz * fct))
            mk = _rad(w, w, 2.0, peak=pk)
            tn = Image.new("RGB", (w, w), PAL["moon_halo"])
            _pc(b, tn, mk, int(cx - w / 2.0), int(cy - w / 2.0))

    def _wglow(self, b):
        # fire glow and moon wash, under the trees
        if self.firelv > 0.05:
            w = max(180, int(self.W * 0.58))
            h = max(70, int(self.ground_rows * self.ch * 2.2))
            mk = _rad(w, h, 2.0, peak=int(22 + self.firelv * 7))
            tn = Image.new("RGB", (w, h), (106, 56, 28))
            _pc(b, tn, mk, int(self.fire_x * self.cw - w / 2.0),
                int(self.ground_top * self.ch - h * 0.92))
        w2 = max(120, int(self.W * 0.42))
        h2 = max(50, int(self.ground_rows * self.ch * 1.4))
        mk2 = _rad(w2, h2, 1.6, peak=40)
        tn2 = Image.new("RGB", (w2, h2), (190, 214, 232))
        cx = self.moon_pos[0] * self.cw
        cy = self.ground_top * self.ch + h2 * 0.22
        _pc(b, tn2, mk2, int(cx - w2 / 2.0), int(cy - h2 * 0.5))

    def _pg(self):
        # prebuilt glow masks
        w = max(100, int(self.W * 0.42))
        h = max(80, int(self.H * 0.46))
        self.fire_glow_size = (w, h)
        self.fire_glow_alpha = _rad(w, h, 2.8, peak=205)
        self.fire_glow_box = (int(self.fire_x * self.cw - w / 2.0),
                              int(self.fire_y * self.ch - h * 0.56))
        self.fire_glow_tints = {}

        if not self.cabin_on or self.cabin_window is None:
            self.cabin_glow_alpha = None
            return
        w2 = max(28, int(self.cw * 7))
        h2 = max(22, int(self.ch * 6))
        self.cabin_glow_size = (w2, h2)
        self.cabin_glow_alpha = _rad(w2, h2, 2.4, peak=150)
        wx, wy = self.cabin_window
        self.cabin_glow_box = (int(wx * self.cw + self.cw * 0.5 - w2 / 2.0),
                               int(wy * self.ch + self.ch * 0.5 - h2 / 2.0))
        self.cabin_glow_tints = {}

    def _mp(self):
        if not hasattr(self, "moon_pos"):
            return
        g = random.Random(0x4D4F4F4E)   # fixed, same moon always
        col, row = self.moon_pos
        sz = int(cl(min(self.W, self.H) * 0.105, 48, 150))
        r = sz / 2.0
        cx = (col + 0.5) * self.cw
        cy = (row + 0.5) * self.ch
        rx = r / max(1, self.cw)
        ry = r / max(1, self.ch)
        x0 = max(0, int(col - rx))
        x1 = min(self.cols - 1, int(col + rx) + 1)
        y0 = max(0, int(row - ry))
        y1 = min(self.ground_top - 1, int(row + ry) + 1)
        cr = ((0.10, -0.18, 0.15, 0.12), (0.30, 0.20, 0.13, 0.11),
              (-0.28, 0.16, 0.11, 0.09))
        for y in range(y0, y1 + 1):
            py = (y + 0.5) * self.ch
            for x in range(x0, x1 + 1):
                pxX = (x + 0.5) * self.cw
                d = math.hypot(pxX - cx, py - cy)
                if d > r:
                    continue
                nx = (pxX - cx) / r
                ny = (py - cy) / r
                inCrater = any(((nx - a) / cc) ** 2 + ((ny - b) / e) ** 2 < 1.0
                               for a, b, cc, e in cr)
                if d > r - max(self.cw, self.ch) * 0.65:
                    ch, tn = "0", "moon"
                elif inCrater:
                    ch = g.choice("oO")
                    tn = "moon_surface" if g.random() < 0.75 else "moon_dim"
                else:
                    rl = g.random()
                    if rl < 0.12:
                        ch, tn = "o", "moon_dim"
                    elif rl < 0.48:
                        ch, tn = "O", "moon_surface"
                    else:
                        ch, tn = "0", "moon"
                self.base.paste(PAL[tn], (x * self.cw, y * self.ch), self.atlas.mk(ch))

    def _os(self, ts):
        # clear branch on the right of a near tree
        tg = int(self.ground_top * 0.42)
        best = None
        for t in ts:
            if t.get("depth", 0) < 2:
                continue
            if abs(t["x"] - self.fire_x) < self.cols * 0.12:
                continue
            if (self.cabin_bounds and self.cabin_bounds[0] - 6 <= t["x"]
                    <= self.cabin_bounds[2] + 6):
                continue
            cs = [q for q in t["cells"] if abs(q[1] - tg) <= 3]
            if not cs:
                continue
            x, y = max(cs, key=lambda q: q[0])[:2]
            if x + 2 >= self.cols or y < 2:
                continue
            cd = (x + 1, y - 1)
            if best is None or abs(cd[1] - tg) < abs(best[1] - tg):
                best = cd
        self.owl_pos = best

    def _cl(self):
        # cells the sparkle and warm passes may touch
        self.spark_cells = []
        self.warm_cells = []
        rad = max(7.0, self.cols * 0.13)
        for y in range(self.rows):
            for x in range(self.cols):
                ch = self.chars[y][x]
                if not ch:
                    continue
                if (y < self.ground_top and ch in "*'"
                        and self.colors[y][x] in ("snow", "snow_mid", "snow_far")):
                    self.spark_cells.append((x, y))
                if y >= self.fire_y - int(self.rows * 0.55):
                    if y < self.fire_y and ch not in "/\\_-~*'":
                        continue
                    d = math.hypot(x - self.fire_x, (y - self.fire_y) * 2.0)
                    if d < rad:
                        tn = "ground_warm" if y >= self.fire_y else "tree_warm"
                        self.warm_cells.append((x, y, d, ch, tn))

    def _ns(self):
        if not self.snow_on:
            return 0
        return max(0, int(self.cols * self.snowlv / 1.85))

    def sdir(self, v):
        v = nd(v)
        if v == self.snow_direction:
            return
        pv = self.snow_direction
        self.snow_direction = v
        if v == "random":
            # keep the wave continuous
            st = 1.0 if pv == "left" else -1.0
            self.snow_dir_phase = (math.asin(st) - self.t * RAND_RATE) % math.tau

    def _dr(self):
        if self.snow_direction == "down":
            return 0.0
        k = (0.7 + abs(self.wind) * 1.15) * (0.75 + 0.25 * self.gust)
        if self.snow_direction == "left":
            return -k
        if self.snow_direction == "random":
            wv = math.sin(self.t * RAND_RATE + self.snow_dir_phase)
            return k * math.tanh(2.6 * wv)
        return k

    def _ht(self, x, y):
        # near enough to the fire to melt
        if self.firelv <= 0.05:
            return False
        sp = self.rows * (0.10 + 0.035 * self.firelv)
        if y < self.fire_y - sp or y > self.fire_y + 2:
            return False
        return abs(x - self.fire_x) <= 1.5 + self.firelv * 1.15 + (self.fire_y - y) * 0.045

    def _pcv(self):
        # candidate cells for settled snow
        self.cover = {}
        self.cover_candidates = []
        self.cover_candidate_set = set()
        self.cover_branch = {}
        bot = self.rows - (1 if self.chrome else 0)
        for y in range(self.ground_top + 1, max(self.ground_top + 1, bot - 1)):
            for x in range(self.cols):
                if self.chars[y][x] is None or self._ht(x, y):
                    continue
                self.cover_candidates.append((x, y, False))
                self.cover_candidate_set.add((x, y))
                self.cover_branch[(x, y)] = False
        for y in range(1, self.ground_top):
            for x in range(self.cols):
                if self.owners[y][x] is None or self._ht(x, y):
                    continue
                ch = self.chars[y][x]
                if ch is None or ch not in (FOL + TSNOW):
                    continue
                if self.chars[y - 1][x] is not None:
                    continue
                self.cover_candidates.append((x, y, True))
                self.cover_candidate_set.add((x, y))
                self.cover_branch[(x, y)] = True

    def _ucv(self, dt):
        # settle and melt
        def _add():
            if not self.cover_candidates:
                return
            lm = max(12, int(len(self.cover_candidates) * 0.24))
            if len(self.cover) >= lm:
                return
            # mostly grow next to what already settled
            if self.cover and random.random() < 0.65:
                sx, sy = random.choice(tuple(self.cover))
                for _ in range(5):
                    x = sx + random.choice((-2, -1, -1, 0, 1, 1, 2))
                    y = sy + random.choice((-1, -1, 0, 0, 1))
                    if (x, y) not in self.cover_candidate_set:
                        continue
                    if self._ht(x, y):
                        continue
                    br = self.cover_branch.get((x, y), False)
                    dp = self.cover.get((x, y), (0, br))[0]
                    if dp >= 3:
                        continue
                    self.cover[(x, y)] = (dp + 1, br)
                    return
            for _ in range(4):
                x, y, br = random.choice(self.cover_candidates)
                if self._ht(x, y):
                    continue
                dp = self.cover.get((x, y), (0, br))[0]
                if dp >= 3:
                    continue
                self.cover[(x, y)] = (dp + 1, br)
                return

        if self.accumulate and self.snow_on and self.snowlv > 0.15:
            self.cover_build += dt * (0.45 + self.snowlv * 0.8)
            st = int(self.cover_build)
            if st:
                self.cover_build -= st
                for _ in range(min(st, 8)):
                    _add()
        else:
            self.cover_build = 0.0
        self.cover_melt += dt
        if self.cover_melt < 0.45:
            return
        self.cover_melt = 0.0
        if not self.cover:
            return
        gw = self.accumulate and self.snow_on and self.snowlv > 0.15
        fo = self.firelv > 0.1
        for k, (dp, br) in list(self.cover.items()):
            x, y = k
            if fo and self._ht(x, y):
                dp -= 2 if self.firelv > 1.6 else 1
            elif not gw and random.random() < 0.02:
                dp -= 1
            if dp <= 0:
                self.cover.pop(k, None)
            elif dp != self.cover[k][0]:
                self.cover[k] = (dp, br)

    def _cvr(self, img, q):
        for (x, y), (dp, br) in self.cover.items():
            if q >= 3 and br and (x + y) % 2:
                continue
            if dp == 1:
                ch, col = "'", "snow_far"
            elif dp == 2:
                ch, col = "*", "snow_far"
            else:
                ch, col = "*", "snow_mid"
            px = x * self.cw
            if br:
                px += self._sh(x, y)
            img.paste(self.atlas.sd(col), (px, y * self.ch), self.atlas.mk(ch))

    def _nf(self):
        return max(0, int(self.cols * self.flylv / 26))

    def ssn(self, lvl):
        self.snowlv = cl(lvl, 0.0, 10.0)
        tg = self._ns()
        while len(self.snow) > tg:
            self.snow.pop()
        while len(self.snow) < tg:
            self.snow.append(flk(self.cols, self.rows))

    def sfl(self, lvl):
        self.flylv = cl(lvl, 0.0, 3.0)
        tg = self._nf()
        tp, bt = self.rows * 0.30, max(self.rows * 0.31, self.ground_top - 2)
        while len(self.flies) > tg:
            self.flies.pop()
        while len(self.flies) < tg:
            self.flies.append(fly(self.cols, tp, bt))

    def up(self, dt):
        dt = min(dt, 0.2) * self.speed
        self.t += dt
        self.gust = (1.0 + 0.35 * math.sin(self.t * 0.23)
                     + 0.16 * math.sin(self.t * 0.71 + 2.0))
        tg = self._dr()
        se = 12.0 if self.snow_direction == "down" else 6.0
        ez = 1.0 - math.exp(-dt * se)
        self.snow_drift += (tg - self.snow_drift) * ez
        if abs(self.snow_drift) < 0.004 and abs(tg) < 0.004:
            self.snow_drift = 0.0
        dr = self.snow_drift
        fl = self.snow_direction != "down"
        alive = []
        for f in self.snow:
            sp = LAYERS[f.layer]
            f.y += f.fall * dt
            sw = (math.sin(self.t * (0.7 + f.layer * 0.3) + f.phase) * f.sway
                  if fl else 0.0)
            dh = dr
            if self.snow_direction == "random":
                dh *= (0.65 + 0.35 * math.sin(self.t * 0.47 + f.phase * 0.7))
            f.x += (dh * sp.wind_factor + sw) * dt
            # off the side, hand over or wrap
            if f.x < -4.0 or f.x > self.cols + 4.0:
                sd = 1 if f.x > self.cols + 4.0 else -1
                if self.snow_handoff:
                    self.handoffs.append((f, sd, cl(f.y / max(1, self.rows), 0.0, 1.02)))
                    continue
                f.wrap(self.cols, sd)
            if f.y >= self.land_y:
                # landed, small puff, respawn
                if 0.0 <= f.x < self.cols and len(self.motes) < 80 and random.random() < 0.35:
                    self.motes.append(mot(f.x, self.land_y, "land"))
                f.again(self.cols, self.rows)
                alive.append(f)
                continue
            if self._ht(f.x, f.y):
                if random.random() < 0.35 + self.firelv * 0.12:
                    if len(self.motes) < 90:
                        self.motes.append(mot(f.x, f.y, "steam"))
                    f.again(self.cols, self.rows)
            alive.append(f)
        self.snow = alive
        self._um(dt)
        self._ucv(dt)

        self._ng()
        if self.firelv > 0.0:
            self.fire_acc += dt * 22.0
            while self.fire_acc >= 1.0:
                self.fire_acc -= 1.0
                self.fst()
            sm = min(1.0, dt * 18)
            self.display_heat = [o + (n - o) * sm
                                 for o, n in zip(self.display_heat, self.heat_grid)]

        if self.firelv > 0.1:
            for e in self.embers:
                e.px, e.py = e.x, e.y
                e.y -= e.rise * dt
                e.x += (self.wind * 0.10 + math.sin(self.t * 2.4 + e.phase) * 0.6) * dt
                e.life -= dt
                if e.life <= 0.0 or e.y < self.fire_y - self.rows * 0.18:
                    e.again(self.fire_x, self.fire_y)
            for s in self.smoke:
                s.y -= s.rise * dt
                s.x += (self.wind * 0.09 + math.sin(self.t * 0.8 + s.phase) * 0.22) * dt
                s.life -= dt
                if s.life <= 0.0 or s.y < 0:
                    s.again(self.fire_x, self.fire_y)

        tp = self.rows * 0.30
        bt = max(tp + 1, self.ground_top - 1)
        for fy in self.flies:
            fy.vx = cl(fy.vx + random.uniform(-0.35, 0.35), -1.3, 1.3)
            fy.vy = cl(fy.vy + random.uniform(-0.25, 0.25), -0.7, 0.7)
            fy.x += (fy.vx + math.sin(self.t * 0.7 + fy.phase) * 0.30) * dt
            fy.y += (fy.vy + math.sin(self.t * 1.1 + fy.phase * 1.7) * 0.18) * dt
            if fy.x < 0.0 or fy.x > self.cols - 1:
                fy.vx = -fy.vx
                fy.x = cl(fy.x, 0.0, float(self.cols - 1))
            if fy.y < tp or fy.y > bt:
                fy.vy = -fy.vy
                fy.y = cl(fy.y, tp, bt)

        # meteors
        if self.meteors_on:
            self.meteor_timer -= dt
            if self.meteor_timer <= 0.0:
                if self.ground_top >= 12:
                    sd = random.choice((-1, 1))
                    spd = self.cols * random.uniform(0.30, 0.52)
                    self.meteors.append({
                        "x": random.uniform(self.cols * 0.18, self.cols * 0.82),
                        "y": random.uniform(max(2.0, self.ground_top * 0.04),
                                            max(4.0, self.ground_top * 0.30)),
                        "vx": spd * float(sd), "vy": spd * random.uniform(0.42, 0.68),
                        "life": random.uniform(1.1, 1.8),
                        "trail": max(12, int(round(self.cols * 0.11))),
                    })
                self.meteor_timer = random.uniform(4.0, 10.0)
        if self.meteors:
            live_ = []
            for m in self.meteors:
                m["x"] += m["vx"] * dt
                m["y"] += m["vy"] * dt
                m["life"] -= dt
                if m["life"] > 0.0 and -30.0 < m["x"] < self.cols + 30.0:
                    live_.append(m)
            self.meteors = live_

    def _um(self, dt):
        if not self.motes:
            return
        alive = []
        for m in self.motes:
            wd = self.wind * 0.03 if m.kind == "steam" else 0.0
            m.x += (m.vx + wd) * dt
            m.y += m.vy * dt
            m.life -= dt
            if m.life > 0.0 and 0 <= m.y < self.rows + 1:
                alive.append(m)
        self.motes = alive

    def _gl(self, img, x, y, ch, col, bloom=False, big=False):
        px, py = int(x) * self.cw, int(y) * self.ch
        if px <= -self.cw or py <= -self.ch or px >= self.W or py >= self.H:
            return
        if bloom:
            tl = self.atlas.bs(col)
            img.paste(tl, (px - (tl.width - self.cw) // 2,
                           py - (tl.height - self.ch) // 2), self.atlas.blm)
        if big:
            mk = self.atlas.fmk
            bw, bh = mk.size
            img.paste(self.atlas.fs(col),
                      (px - (bw - self.cw) // 2, py - (bh - self.ch) // 2), mk)
        else:
            img.paste(self.atlas.sd(col), (px, py), self.atlas.mk(ch))

    def _swk(self, q):
        if (not self.swayon or q >= 3 or abs(self.wind) <= 0.01
                or not getattr(self, "tree_layers", None)):
            return 0.0
        return (1.0, 1.0, 0.65, 0.0)[q]

    def _bd(self, t, q):
        # lean now, in cells
        k = self._swk(q)
        if k <= 0.0:
            return 0.0
        dp = t.get("depth", 1)
        if q >= 2 and dp < 2:
            return 0.0
        if q == 1 and dp < 1:
            return 0.0
        wv = (math.sin(self.t * t["sway_speed"] + t["sway_phase"]) * 0.72
              + math.sin(self.t * t["sway_speed"] * 2.35
                         + t["sway_phase"] * 1.7 + 0.9) * 0.28)
        k2 = math.tanh(abs(self.wind) * 0.55) * (0.30 + 0.70 * self.gust)
        cs = math.copysign(k2, self.wind) * t["sway_amp"] * (0.85 + 0.45 * wv)
        # edge trees stay off the border
        if t.get("edge_clip_left") and cs > 0.0:
            cs = 0.0
        elif t.get("edge_clip_right") and cs < 0.0:
            cs = 0.0
        return cs * k

    def _sh(self, x, y):
        if not (0 <= y < self.rows and 0 <= x < self.cols):
            return 0
        o = self.owners[y][x]
        if o is None:
            return 0
        if y >= o.get("canopy_base", self.ground_top):
            return 0
        it = getattr(self, "_tree_bends", {}).get(id(o))
        if not it:
            return 0
        sp, en = it
        sn = max(1, en["base_row"] - en["top_row"])
        fr = 1.0 - (y - en["top_row"]) / sn
        return int(round(sp * cl(fr, 0.0, 1.0)))

    def _pov(self, img):
        if self.cabin_overlay is not None:
            ov, x, y = self.cabin_overlay
            img.paste(ov, (x, y), ov)

    def _cmp(self, img, q):
        lys = getattr(self, "tree_layers", None)
        if not lys:
            return
        self._tree_bends = {}
        act = self._swk(q) > 0.0
        for en in lys:
            t = en["tree"]
            bd = self._bd(t, q) if act else 0.0
            sp = bd * self.cw
            im = en["img"]
            if abs(sp) < 0.75:
                img.paste(im, (en["x"], en["y"]), im)
                self._tree_bends[id(t)] = (0.0, en)
                continue
            self._tree_bends[id(t)] = (sp, en)
            lh = max(1, en["h"])
            by = en["y"] + self.ch * 0.5
            # more shift higher up
            for bnd in en["bands"]:
                fr = 1.0 - (bnd["mid"] * self.ch - by) / lh
                bs = int(round(sp * cl(fr, 0.0, 1.0)))
                img.paste(bnd["img"], (en["x"] + bs, bnd["y"]), bnd["img"])

    def stl(self):
        # no animation, trees flat
        img = self.base.copy()
        for en in getattr(self, "tree_layers", []):
            img.paste(en["img"], (en["x"], en["y"]), en["img"])
        self._pov(img)
        return img

    def rnd(self, q=0):
        q = int(cl(int(q), 0, 3))
        self.quality = q
        img = self.base.copy()
        self._au(img, q)
        self._cmp(img, q)
        self._pov(img)
        self._cvr(img, q)
        self._fg(img, q)
        self._wm(img, q)
        self._ow(img)
        self._cg(img, q)
        self._fr(img, q)
        self._sm(img)
        self._sn(img, q)
        self._mo(img)
        self._sr(img, q)
        self._mts(img, q)
        self._fl(img, q)
        self._sp(img, q)
        self._ch(img, q)
        if self.show_help:
            self._hb(img)
        elif time.monotonic() < self.hint_until:
            self._hn(img)
        if self.chrome:
            self._br(img)
        return img

    def _fg(self, img, q):
        if (not self.glowon or self.firelv <= 0.0 or q >= 3
                or not hasattr(self, "fire_glow_alpha")):
            return
        fl = (0.64 + 0.16 * math.sin(self.t * 6.4)
              + 0.09 * math.sin(self.t * 11.7 + 1.9) + 0.05 * math.sin(self.t * 2.1))
        k = (1.0, 0.82, 0.55, 0.0)[q]
        lv = max(1, min(5, int(round(fl * k * 5))))
        tn = self.fire_glow_tints.get(lv)
        if tn is None:
            f = lv / 5.0
            tn = Image.new("RGB", self.fire_glow_size,
                           (int(255 * f), int(162 * f), int(64 * f)))
            self.fire_glow_tints[lv] = tn
        _pc(img, tn, self.fire_glow_alpha, self.fire_glow_box[0], self.fire_glow_box[1])

    def _wm(self, img, q):
        if not self.glowon or self.firelv <= 0.0 or not self.warm_cells:
            return
        at = self.atlas
        rad = max(7.0, self.cols * 0.13)
        k = (1.0, 0.80, 0.60, 0.38)[q]
        pu = (0.78 + 0.14 * math.sin(self.t * 5.6) + 0.08 * math.sin(self.t * 9.3 + 1.0))
        for x, y, ds, ch, tn in self.warm_cells:
            fa = max(0.0, 1.0 - ds / rad)
            if random.random() >= fa ** 1.35 * 0.72 * pu * k:
                continue
            if y >= self.fire_y:
                key = ("ground_warm_hot" if fa > 0.62
                       else "ground_warm" if fa > 0.28 else "ground_warm_deep")
            else:
                key = "tree_warm" if fa > 0.42 else "fire_outer"
                if random.random() < 0.15:
                    key = "tree_bright"
            dx = self._sh(x, y)
            img.paste(at.sd(key), (x * self.cw + dx, y * self.ch), at.mk(ch))

    def _ng(self):
        # grid follows the fire level
        h = cl(int(8 + self.firelv * 5.0), 8, 20)
        mh = 3.0 + self.firelv * 2.6
        w = int(2 * math.ceil(mh) + 3)
        dm = (w, h)
        if dm != self._fire_dims:
            self._fire_dims = dm
            self.heat_grid = [0.0] * (w * h)
            self.display_heat = [0.0] * (w * h)
        return self._fire_dims

    def fst(self):
        # diffusion, bottom reseeded each step
        gw, gh = self._fire_dims
        gr = self.heat_grid
        it = max(0.05, self.firelv)
        cx = (gw - 1) / 2.0
        ph = self.t * 9.0
        bt = (gh - 1) * gw
        for x in range(gw):
            ds = abs(x - cx) / (gw / 2.0)
            pf = max(0.0, 1 - ds ** 1.8)
            fk = 0.78 + 0.32 * math.sin(ph + x * 0.9) + 0.10 * random.random()
            gr[bt + x] = min(1.5, pf * it * fk)
        ln = 1 if self.wind > 0.8 else (-1 if self.wind < -0.8 else 0)
        clg = 1.0 / gh / (it ** 0.6)
        for y in range(gh - 1):
            rs, bsr = y * gw, (y + 1) * gw
            for x in range(gw):
                rl = random.random()
                sx = x + (-1 if rl < 0.28 else (1 if rl > 0.72 else 0))
                if ln and random.random() < 0.35:
                    sx += ln
                sx = 0 if sx < 0 else (gw - 1 if sx >= gw else sx)
                v = (gr[bsr + sx] - clg * (0.45 + random.random())
                     - 0.02 * abs(x - cx) / max(1.0, cx))
                gr[rs + x] = v if v > 0.0 else 0.0

    def _fr(self, img, q):
        if self.firelv <= 0.0:
            return
        gw, gh = self._fire_dims
        ht = self.display_heat
        cx = (gw - 1) / 2.0
        by = self.fire_y
        for y in range(gh):
            sy = by - (gh - 1 - y)
            if sy < 0:
                continue
            rs = y * gw
            for x in range(gw):
                v = ht[rs + x]
                if v <= 0.03:
                    continue
                sx = self.fire_x + int(round(x - cx))
                if v >= 1.05:
                    ch, col = random.choice("@8O0"), "fire_core"
                elif v >= 0.75:
                    ch = random.choice("8O0o")
                    col = "fire_bright" if random.random() < 0.6 else "fire_core"
                elif v >= 0.45:
                    ch, col = random.choice("*+^o"), "fire_mid"
                elif v >= 0.18:
                    ch, col = random.choice(".'`^"), "fire_outer"
                else:
                    if random.random() < 0.4:
                        continue
                    ch, col = random.choice(".'`"), "fire_deep"
                bl = (q == 0 and col in ("fire_core", "fire_bright")
                      and random.random() < 0.12)
                self._gl(img, sx, sy, ch, col, bloom=bl)

        for e in self.embers:
            if e.y < 0:
                continue
            ag = 1.0 - e.life / max(0.01, e.max_life)
            if ag < 0.18:
                col = "ember_hot"
            elif ag < 0.55:
                col = "ember"
            elif ag < 0.82:
                col = "fire_outer"
            else:
                col = "fire_deep"
            self._gl(img, e.x, e.y + 0.7, ".", "fire_deep")
            self._gl(img, e.x, e.y, e.char, col, bloom=(q == 0 and ag < 0.30))

    def _sm(self, img):
        if self.firelv <= 0.15:
            return
        for i, s in enumerate(self.smoke):
            fr = s.life / max(s.max_life, 0.01)
            if fr < 0.10 or s.y < 0:
                continue
            wb = math.sin(self.t * 0.9 + s.phase) * 0.55
            if fr > 0.72:
                ch = "~" if i % 2 else ":"
                col = "smoke_light" if i % 2 else "smoke_warm"
            elif fr > 0.42:
                ch, col = ":", "smoke"
            elif fr > 0.20:
                ch, col = ".", "smoke_dim"
            else:
                ch, col = "'", "smoke_dim"
            self._gl(img, s.x + wb * 0.6, s.y, ch, col)
            if self.quality < 2 and fr > 0.30:
                self._gl(img, s.x - wb * 0.7, s.y + 0.7, "'", "smoke_dim")

    def _cg(self, img, q):
        if (not self.cabin_on or not self.glowon
                or self.cabin_glow_alpha is None or q >= 3):
            return
        fl = 0.75 + 0.14 * math.sin(self.t * 1.3) + 0.07 * math.sin(self.t * 2.7 + 0.6)
        k = (1.0, 0.82, 0.55, 0.0)[q]
        lv = max(1, min(5, int(round(fl * k * 5))))
        tn = self.cabin_glow_tints.get(lv)
        if tn is None:
            f = lv / 5.0
            tn = Image.new("RGB", self.cabin_glow_size,
                           (int(255 * f), int(196 * f), int(120 * f)))
            self.cabin_glow_tints[lv] = tn
        _pc(img, tn, self.cabin_glow_alpha, self.cabin_glow_box[0], self.cabin_glow_box[1])

    def _ch(self, img, q):
        # chimney smoke
        if not self.cabin_on or self.cabin_chimney is None:
            return
        cx, ty = self.cabin_chimney
        ct = 34 if q < 2 else 26
        sp = max(16.0, min(22.0, self.ground_top * 0.38))
        for i in range(ct):
            ag = (self.t * (0.055 + 0.004 * (i % 5)) + i / ct) % 1.0
            if ag < 0.02:
                continue
            cu = math.sin(self.t * 0.55 + i * 1.4 + ag * 4.0) * (0.35 + ag * 1.8)
            x = cx + 0.5 + self.wind * ag * 0.55 + cu
            y = ty - ag * sp
            if y < 0.0:
                continue
            w = 1.0 + ag * 2.6
            for k in (-2, -1, 0, 1, 2):
                of = k * 0.8
                if abs(of) > w:
                    continue
                sx = x + of + math.sin(self.t * 0.45 + i * 1.2 + k) * 0.28
                sy = y + (0.35 if k % 2 else -0.1)
                if k == 0:
                    if ag < 0.17:
                        ch, col = "@", "smoke_warm"
                    elif ag < 0.40:
                        ch, col = ("O" if i % 2 else "@"), "smoke_light"
                    elif ag < 0.68:
                        ch, col = "o", "smoke_light"
                    elif ag < 0.87:
                        ch, col = "~", "smoke"
                    else:
                        ch, col = ":", "smoke_dim"
                elif abs(k) == 1:
                    if ag < 0.45:
                        ch, col = "o", "smoke_light"
                    elif ag < 0.78:
                        ch, col = ":", "smoke"
                    else:
                        ch, col = ".", "smoke_dim"
                else:
                    if ag < 0.55:
                        ch, col = ":", "smoke"
                    else:
                        ch, col = ".", "smoke_dim"
                self._gl(img, sx, sy, ch, col)

    def _au(self, img, q):
        if not self.aurora_on or self.ground_top < 14:
            return
        stp = 1 if q <= 1 else 2
        mx_, my_ = self.moon_pos
        for x in range(0, self.cols, stp):
            lm = min(self.tree_tops[x] - 1, self.ground_top - 2)
            if lm <= 4:
                continue
            bd = (0.220 + 0.045 * math.sin(x * 0.035 + self.t * 0.09)
                  + 0.022 * math.sin(x * 0.11 - self.t * 0.15))
            ct = self.ground_top * bd
            hg = max(4.5, self.ground_top * 0.135)
            lw = max(1, int(ct - hg))
            hi = min(lm, int(ct + hg) + 1)
            for y in range(lw, hi):
                if self.chars[y][x] is not None:
                    continue
                if (x - mx_) ** 2 + ((y - my_) * 1.8) ** 2 <= 64.0:
                    continue
                f = 1.0 - abs(y - ct) / hg
                if f <= 0.0:
                    continue
                if f < 0.30 and (x + y) % 2:
                    continue
                # fold, for depth
                fd = (math.sin(self.t * 0.40 + x * 0.070 + y * 0.45)
                      + 0.55 * math.sin(self.t * 0.23 - x * 0.155 + y * 0.80 + 1.1))
                if fd < -0.90 + 0.55 * f:
                    continue
                if f > 0.70:
                    if fd > -0.30:
                        ch, col = "|", "aurora_bright"
                    else:
                        ch, col = ":", "aurora_mid"
                elif f > 0.42:
                    if fd > -0.10:
                        ch, col = "|", "aurora_mid"
                    elif fd > -0.55:
                        ch, col = ":", "aurora_mid"
                    else:
                        ch, col = ":", "aurora_dim"
                elif f > 0.18:
                    ch, col = ":", ("aurora_mid" if fd > 0.0 else "aurora_dim")
                else:
                    if (x + y) % 4:
                        continue
                    ch, col = ".", "aurora_far"
                self._gl(img, x, y, ch, col, bloom=(q == 0 and f > 0.84 and fd > 0.30))
            vl = int(self.ground_top * (0.055 + 0.02 * math.sin(x * 0.05 + self.t * 0.07)))
            if 1 <= vl < lm and self.chars[vl][x] is None:
                if (x * 5 + int(self.t * 0.3)) % 7 < 2:
                    self._gl(img, x, vl, ".", "aurora_far")

    def _mts(self, img, q):
        if not self.meteors_on or not self.meteors:
            return
        for m in self.meteors:
            sp = math.hypot(m["vx"], m["vy"])
            if sp <= 0.0:
                continue
            ux = m["vx"] / sp
            uy = m["vy"] / sp
            tr = m["trail"]
            for st in range(tr):
                x = int(round(m["x"] - ux * st * 0.62))
                y = int(round(m["y"] - uy * st * 0.62))
                if not (0 <= x < self.cols and 0 <= y < self.rows):
                    continue
                lm = min(self.tree_tops[x] - 1, self.ground_top - 2)
                if y >= lm or self.chars[y][x] is not None:
                    continue
                sl = "\\" if ux > 0 else "/"
                if st == 0:
                    ch, col = "@", "meteor"
                elif st < tr * 0.30:
                    ch, col = "*", "meteor"
                elif st < tr * 0.62:
                    ch, col = sl, "meteor"
                else:
                    ch, col = sl, "meteor_dim"
                self._gl(img, x, y, ch, col, bloom=(q == 0 and st == 0))

    def _ow(self, img):
        if self.owl_pos == None:
            return
        x, y = self.owl_pos
        bl = (int(self.t * 0.8 + self.owl_phase) % 9) == 0
        ey = "-" if bl else "o"
        ec = "bark_dim" if bl else "ember"
        for dx, dy, ch, col in ((-1, -1, ey, ec), (0, -1, "^", "snow_mid"),
                                (1, -1, ey, ec), (-1, 0, "(", "bark_mid"),
                                (0, 0, "v", "bark_mid"), (1, 0, ")", "bark_mid")):
            self._gl(img, x + dx, y + dy, ch, col)

    def _sn(self, img, q):
        if not self.snow:
            return
        at = self.atlas
        mk = at.fmk
        bw, bh = mk.size
        ox, oy = (bw - self.cw) // 2, (bh - self.ch) // 2
        dr = getattr(self, "snow_drift", self._dr())
        wd = 1 if dr >= 0 else -1
        ln = min(1.0, abs(dr) / 5.0)
        for i, f in enumerate(self.snow):
            ly = f.layer
            if q >= 3:
                if ly == 0:
                    continue
                if ly == 1 and i % 2:
                    continue
            elif q >= 2 and ly == 0 and i % 2:
                continue
            sp = LAYERS[ly]
            px = int(f.x) * self.cw
            py = int(f.y) * self.ch
            if px <= -self.cw or py <= -self.ch or px >= self.W or py >= self.H:
                continue
            col = sp.color
            if sp.big_flake:
                img.paste(at.fs(col), (px - ox, py - oy), mk)
                tr = sp.trail and abs(dr) > 0.90 and q < 3
                if tr:
                    tc = "snow_mid" if ly == 2 else "snow_far"
                    sts = (3 if ly == 2 else 2) if q < 2 else 1
                    sl = "\\" if wd > 0 else "/"
                    for st in range(1, sts + 1):
                        self._gl(img, f.x - wd * st * 1.0, f.y - st * (0.48 + 0.38 * ln),
                                 sl, tc)
            else:
                img.paste(at.sd(col), (px, py), at.mk(f.char))
                if sp.trail and abs(dr) > 0.9 and q < 3:
                    sl = "\\" if wd > 0 else "/"
                    self._gl(img, f.x - wd * 0.95, f.y - 0.55, sl, "snow_far")

    def _mo(self, img):
        for m in self.motes:
            fr = m.life / max(0.01, m.max_life)
            if fr <= 0.12:
                continue
            if m.kind == "steam":
                col = m.color if fr > 0.45 else "smoke_dim"
            else:
                col = m.color if fr > 0.50 else "snow_far"
            self._gl(img, m.x, m.y, m.char, col)

    def _sr(self, img, q):
        if not self.stars:
            return
        at = self.atlas
        lm = (len(self.stars), 520, 320, 160)[q]
        sts = self.stars if lm >= len(self.stars) else self.stars[:lm]
        for x, y, ch, col, mg, ph, sp in sts:
            v = 0.5 + 0.5 * math.sin(self.t * sp + ph)
            if mg < 0.32 and v < 0.22:
                continue
            if mg > 0.88 and q < 2:
                self._gl(img, x, y, ch, col, bloom=(q == 0))
                continue
            key = col
            if v > 0.84 and mg >= 0.50:
                key = "star_feature"
            elif v < 0.30:
                key = "star_faint" if mg < 0.75 else "star_dim"
            elif v > 0.55 and mg >= 0.30:
                key = "star"
            img.paste(at.sd(key), (x * self.cw, y * self.ch), at.mk(ch))

    def _fl(self, img, q):
        for f in self.flies:
            gl = (math.sin(self.t * f.blink + f.phase) + 1.0) / 2.0
            if gl <= 0.38:
                continue
            x = f.x + math.sin(self.t * 0.9 + f.phase) * 0.35
            y = f.y + math.sin(self.t * 1.3 + f.phase * 1.7) * 0.25
            self._gl(img, x, y, "*", "fly", bloom=(q < 2 and gl > 0.62))
            if gl > 0.82:
                self._gl(img, x - 0.5, y + 0.6, "'", "fly")

    def _sp(self, img, q):
        # snow catching moonlight
        if not self.spark_cells:
            return
        at = self.atlas
        sd = at.sd("snow")
        lm = (max(12, self.cols // 8), max(8, self.cols // 12), 6, 3)[q]
        for x, y in random.sample(self.spark_cells, min(len(self.spark_cells), lm)):
            if random.random() < 0.55:
                dx = self._sh(x, y)
                img.paste(sd, (x * self.cw + dx, y * self.ch), at.mk(self.chars[y][x]))

    def hk(self):
        # bar contents, redraw only on change
        return (round(self.speed, 2), round(self.wind, 1), round(self.snowlv, 1),
                self.snow_on, self.snow_direction, round(self.firelv, 1),
                round(self.flylv, 1), self.glowon, self.swayon, self.forest_type,
                self.cabin_on, self.fps, self.target_fps, self.quality,
                self.preset_name, self.seed, self.paused, self.W)

    def _br(self, img):
        k = self.hk()
        if getattr(self, "bar_key", None) != k:
            bar = Image.new("RGB", (self.W, self.ch))
            d = ImageDraw.Draw(bar)
            for y in range(self.ch):
                sh = y / max(1, self.ch - 1)
                d.line((0, y, self.W, y), fill=mx(PAL["bar_bg_top"], PAL["bar_bg"], sh))
            d.line((0, 0, self.W, 0), fill=PAL["bar_edge"])
            d.line((0, self.ch - 1, self.W, self.ch - 1), fill=(3, 5, 10))
            d.line((0, 0, 0, self.ch - 1), fill=PAL["bar_accent"])

            ti = " WINTER NIGHT"
            x = 3
            d.text((x, 1), ti, font=self.atlas.fnt, fill=PAL["bar_bright"])
            x += d.textlength(ti, font=self.atlas.fnt) + self.cw * 0.8
            pr = self.preset_name.upper()[:18]
            d.text((x, 1), pr, font=self.atlas.fnt, fill=PAL["bar_accent"])
            x += d.textlength(pr, font=self.atlas.fnt) + self.cw * 1.2

            ft = "%2d/%d fps" % (self.fps, self.target_fps)
            if self.quality:
                ft += "  q%d" % self.quality
            if self.paused:
                ft += "  PAUSED"
            htx = "  H help"
            re_ = self.W - d.textlength(ft + htx, font=self.atlas.fnt) - 3
            he = self.W - d.textlength(htx, font=self.atlas.fnt) - 3
            d.text((re_, 1), ft, font=self.atlas.fnt, fill=PAL["bar_fg"])
            d.text((he, 1), htx, font=self.atlas.fnt, fill=PAL["bar_accent"])

            lb = SDIR_LBL.get(self.snow_direction, "right")
            st_ = ("snow %.1f %s" % (self.snowlv, lb) if self.snow_on
                   else "snow off %s" % lb)
            sts = ["seed %d" % self.seed, "spd %.2f" % self.speed,
                   "wind %+.1f" % self.wind, st_, "fire %.1f" % self.firelv,
                   "fly %.1f" % self.flylv]
            if self.W >= 980:
                sts.append("glow %s" % ("on" if self.glowon else "off"))
            if self.W >= 1120:
                sts.append("sway %s" % ("on" if self.swayon else "off"))
            if self.W >= 1260:
                sts.append("forest " + FTYPE_LBL.get(self.forest_type, self.forest_type))
            if self.W >= 1260 and self.cabin_on:
                sts.append("cabin on")
            sp_ = "  "
            while (sts and x + d.textlength(sp_.join(sts), font=self.atlas.fnt)
                   > re_ - self.cw):
                sts.pop()
            if sts:
                d.text((x, 1), sp_.join(sts), font=self.atlas.fnt, fill=PAL["bar_fg"])
            self.bar_image = bar
            self.bar_key = k
        img.paste(self.bar_image, (0, self.H - self.ch))

    def _hn(self, img):
        if self.chrome:
            tx = ("Esc quit   F11 full   D desktop   B wallpaper"
                  "   M monitors   H help")
        else:
            tx = "H help      Ctrl+Alt+W windowed      Ctrl+Alt+Q quit"
        k = (self.chrome, self.W, tx)
        if getattr(self, "hint_key", None) != k:
            ms = ImageDraw.Draw(Image.new("RGB", (1, 1)))
            tw = ms.textlength(tx, font=self.atlas.fnt)
            px = max(self.cw * 3, 18)
            py = max(6, self.ch // 2)
            w = int(tw + px * 2)
            h = self.ch + py * 2
            pn = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            pd = ImageDraw.Draw(pn)
            pd.rounded_rectangle((0, 0, w - 1, h - 1), radius=max(4, self.ch // 3),
                                 fill=(7, 11, 18, 216), outline=(42, 62, 82, 235))
            pd.line((px, 1, px + self.cw * 3, 1), fill=PAL["panel_glow"] + (255,), width=1)
            pd.text((px, py - 1), tx, font=self.atlas.fnt, fill=PAL["bar_bright"] + (255,))
            self.hint_image = pn
            self.hint_key = k
        pn = self.hint_image
        img.paste(pn, ((self.W - pn.width) // 2, self.ch), pn)

    def _hb(self, img):
        pn = getattr(self, "help_panel", None)
        if pn is None:
            lns = (
                "  WINTER NIGHT  ", "",
                "  Esc / q     quit", "  space       pause", "  F11         fullscreen",
                "  d           desktop overlay", "  b           wallpaper (all monitors)",
                "  m           wallpaper on chosen monitors", "  p           next preset",
                "  r           new forest", "  f           forest type (species mix)",
                "  l           cabin on / off", "  k / j       cabin style, seasonal trim",
                "  + / -       speed", "  w / W       wind", "  s / S       snow",
                "  n           snowfall on / off", "  a           snow build-up on / off",
                "  x           snow direction (right, left, random, down)",
                "  o           scene settings", "  c / C       campfire",
                "  v / V       fireflies", "  g           warm glow",
                "  t / T       tree sway", "  h           close help", "",
                "  Wallpaper runs behind the desktop icons.",
                "  Press H on the desktop to see this help there.",
                "  Ctrl+Alt+O  scene settings",
                "  Ctrl+Alt+W  close wallpaper, back to window",
                "  Ctrl+Alt+Q  quit from anywhere",
            )
            ms = ImageDraw.Draw(Image.new("RGB", (1, 1)))
            spg = self.ch * 0.38
            bd = "\n".join(lns)
            bb = ms.multiline_textbbox((0, 0), bd, font=self.atlas.fnt, spacing=spg)
            wd = bb[2] - bb[0]
            ht = bb[3] - bb[1]
            px = self.cw * 2.5
            py = self.ch * 1.2
            pw = int(wd + px * 2)
            ph = int(ht + py * 2)
            pn = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
            pd = ImageDraw.Draw(pn)
            pd.rounded_rectangle((0, 0, pw - 1, ph - 1), radius=max(5, self.ch // 2),
                                 fill=(6, 9, 14, 238), outline=(40, 56, 74, 255))
            pd.line((px, py * 0.42, pw - px, py * 0.42), fill=PAL["panel_glow"] + (255,),
                    width=1)
            tx = px - bb[0]
            ty = py - bb[1]
            pd.text((tx, ty), bd, font=self.atlas.fnt, fill=PAL["bar_fg"] + (255,),
                    spacing=spg)
            pd.text((tx, ty), lns[0], font=self.atlas.fnt, fill=PAL["bar_bright"] + (255,))
            self.help_panel = pn
            self.help_pos = (int((self.W - pw) / 2.0), max(2, int((self.H - ph) / 2.0)))
        img.paste(self.help_panel, self.help_pos, self.help_panel)

class Vw:
    def __init__(self, app, window, width, height, chrome, seed, show_hint=True):
        self.app = app
        self.window = window
        self.chrome = chrome
        self.seed = seed
        self.resize_job = None
        self.canvas = tk.Canvas(window, highlightthickness=0, bd=0, bg=hx(BG))
        self.canvas.pack(fill="both", expand=True)
        self.scene = self._n(width, height, show_hint)
        self.photo = ImageTk.PhotoImage(self.scene.stl())
        self.item = self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        self.canvas.bind("<Configure>", self._oc)
        self.canvas.bind("<Button-1>", lambda _e: window.focus_set())
        self.canvas.bind("<Button-3>", app._cx)
        window.bind("<KeyPress>", app.ok)

    def _n(self, width, height, show_hint=False):
        return Scn(width, height, chrome=self.chrome, seed=self.seed,
                   preset=self.app.preset_index, settings=self.app.settings,
                   show_hint=show_hint, target_fps=self.app.target_fps,
                   preset_data=self.app.cp())

    def rb(self, seed=None, width=None, height=None, show_hint=False):
        if seed is not None:
            self.seed = seed
        try:
            width = int(width or self.canvas.winfo_width() or self.scene.W)
            height = int(height or self.canvas.winfo_height() or self.scene.H)
        except Exception:
            return
        if width < 60 or height < 60:
            return
        self.scene = self._n(width, height, show_hint)
        self.scene.show_help = self.app.show_help
        self.scene.fps = self.app.fps
        self.scene.target_fps = self.app.target_fps
        self.photo = ImageTk.PhotoImage(self.scene.stl())
        try:
            self.canvas.itemconfig(self.item, image=self.photo)
        except Exception:
            self.item = self.canvas.create_image(0, 0, anchor="nw", image=self.photo)

    def rnd(self, q):
        s = self.scene
        s.fps = self.app.fps
        s.target_fps = self.app.target_fps
        s.show_help = self.app.show_help
        fr = s.rnd(q)
        try:
            self.photo.paste(fr)
        except Exception:
            self.photo = ImageTk.PhotoImage(fr)
            try:
                self.canvas.itemconfig(self.item, image=self.photo)
            except Exception:
                pass

    def _oc(self, ev):
        w, h = ev.width, ev.height
        if w < 100 or h < 80:
            return
        if abs(w - self.scene.W) <= 2 and abs(h - self.scene.H) <= 2:
            return
        # debounce, drags fire this a lot
        if self.resize_job is not None:
            try:
                self.window.after_cancel(self.resize_job)
            except Exception:
                pass
        self.resize_job = self.window.after(220, lambda: self._ar(w, h))

    def _ar(self, w, h):
        self.resize_job = None
        if self.app.closed:
            return
        try:
            self.rb(width=w, height=h)
        except Exception:
            pass

    def ds(self):
        try:
            self.canvas.destroy()
        except Exception:
            pass

class mpick(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Set as wallpaper")
        self.configure(bg=hx(BG))
        self.resizable(False, False)
        self.transient(app.root)

        ms = _ms()
        if not ms:
            ms = [{"x": 0, "y": 0, "w": max(1, app.root.winfo_screenwidth()),
                   "h": max(1, app.root.winfo_screenheight()), "primary": True}]
        ms.sort(key=lambda m: (not m["primary"], m["x"], m["y"]))
        self._idx = []
        self._vr = []

        bd = tk.Frame(self, bg=hx(BG), padx=18, pady=14)
        bd.pack(fill="both", expand=True)
        tk.Label(bd, text="Put Winter Night on the desktop", bg=hx(BG),
                 fg=hx(PAL["snow"]), font=("Segoe UI", 11, "bold"),
                 anchor="w").pack(fill="x")
        n = len(ms)
        pr = ("1 monitor found. Choose the one to use:" if n == 1
              else "%d monitors found. Choose the ones to use:" % n)
        tk.Label(bd, text=pr, bg=hx(BG), fg=hx(PAL["bar_fg"]),
                 font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=(2, 10))

        ch = tk.Frame(bd, bg=hx(BG))
        ch.pack(fill="x")
        sel = app._smn(ms)
        vd = set(range(1, len(ms) + 1))
        sel &= vd
        if not sel:
            sel = vd
        for i, m in enumerate(ms, 1):
            vr = tk.BooleanVar(value=i in sel)
            lb = "Monitor %d    %d x %d" % (i, m["w"], m["h"])
            if m["primary"]:
                lb += "    primary"
            tk.Checkbutton(
                ch, text=lb, variable=vr, anchor="w", bg=hx(BG),
                fg=hx(PAL["snow_mid"]), activebackground=hx(BG),
                activeforeground=hx(PAL["snow"]), selectcolor=hx(PAL["snow_far"]),
                highlightthickness=0, bd=0, font=("Segoe UI", 10)).pack(fill="x", pady=2)
            self._idx.append(i)
            self._vr.append(vr)

        self.span_var = tk.BooleanVar(value=bool(app.wallpaper_span))
        tk.Checkbutton(
            bd, text="One scene across all selected monitors", variable=self.span_var,
            command=self._sc, anchor="w", bg=hx(BG), fg=hx(PAL["snow_mid"]),
            activebackground=hx(BG), activeforeground=hx(PAL["snow"]),
            selectcolor=hx(PAL["snow_far"]), highlightthickness=0, bd=0,
            font=("Segoe UI", 10)).pack(fill="x", pady=(8, 0))

        self._st = tk.Label(bd, text="", bg=hx(BG), fg=hx(PAL["fire_outer"]),
                            font=("Segoe UI", 9), anchor="w")
        self._st.pack(fill="x", pady=(8, 0))

        rw = tk.Frame(bd, bg=hx(BG))
        rw.pack(fill="x", pady=(8, 0))
        self._bt(rw, "All", lambda: self._sa(True)).pack(side="left")
        self._bt(rw, "None", lambda: self._sa(False)).pack(side="left", padx=(6, 0))
        self._bt(rw, "Set wallpaper", self._ap, primary=True).pack(side="right")
        self._bt(rw, "Cancel", self.ds).pack(side="right", padx=(0, 6))

        self.bind("<Escape>", lambda _e: self.ds())
        self.bind("<Return>", lambda _e: self._ap())
        self.protocol("WM_DELETE_WINDOW", self.ds)
        self.update_idletasks()
        w = self.winfo_reqwidth()
        h = self.winfo_reqheight()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - w) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - h) // 2
        self.geometry("+%d+%d" % (max(0, x), max(0, y)))
        self.after(10, self._fc)

    def _bt(self, parent, text, cmd, primary=False):
        if primary:
            c = dict(bg="#d9e6ec", fg="#0a0f14", activebackground="#ffffff",
                     activeforeground="#0a0f14")
        else:
            c = dict(bg="#1c2732", fg=hx(PAL["snow_mid"]), activebackground="#2a3a47",
                     activeforeground=hx(PAL["snow"]))
        return tk.Button(parent, text=text, command=cmd, relief="flat", bd=0, padx=12,
                         pady=4, cursor="hand2", font=("Segoe UI", 9), **c)

    def _fc(self):
        try:
            self.grab_set()
            self.focus_force()
        except Exception:
            pass

    def _sc(self):
        self.app.wallpaper_span = bool(self.span_var.get())
        self.app.span_var.set(self.app.wallpaper_span)
        self.app._so()

    def _sa(self, v):
        for vr in self._vr:
            vr.set(v)
        self._st.configure(text="")

    def _ap(self):
        ch = [str(i) for i, vr in zip(self._idx, self._vr) if vr.get()]
        if not ch:
            self._st.configure(text="Pick at least one monitor.")
            self.bell()
            return
        self.ds()
        self.app.twl(",".join(ch))

    def ds(self):
        if self.app.wallpaper_picker is self:
            self.app.wallpaper_picker = None
        try:
            self.grab_release()
        except Exception:
            pass
        super().destroy()

class cpanel(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Scene settings")
        self.configure(bg=hx(BG))
        self.resizable(False, False)
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass
        if not app.wallpaper:
            try:
                self.transient(app.root)
            except Exception:
                pass

        bd = tk.Frame(self, bg=hx(BG), padx=18, pady=10)
        bd.pack(fill="both", expand=True)
        tk.Label(bd, text="Scene settings", bg=hx(BG), fg=hx(PAL["snow"]),
                 font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x")
        tk.Label(bd, text="Changes apply immediately.", bg=hx(BG),
                 fg=hx(PAL["bar_fg"]), font=("Segoe UI", 9),
                 anchor="w").pack(fill="x", pady=(2, 8))

        self._sl = {}
        self._ck = {}
        dr = app.settings.get("snow_direction", "right")
        self.direction_var = tk.StringVar(value=nd(dr))

        sn = self._sx(bd, "Snow")
        self._sld(sn, "Amount", "snow", 0.0, 10.0, 0.3, "{:.1f}")
        self._sld(sn, "Wind", "wind", -10.0, 10.0, 0.5, "{:+.1f}")
        self._sld(sn, "Speed", "speed", 0.1, 4.0, 0.1, "{:.2f}")
        rw = tk.Frame(sn, bg=hx(BG))
        rw.pack(fill="x", pady=(4, 2))
        tk.Label(rw, text="Direction", width=10, anchor="w", bg=hx(BG),
                 fg=hx(PAL["snow_mid"]), font=("Segoe UI", 9)).pack(side="left")
        for nm in SDIRS:
            tk.Radiobutton(rw, text=nm.title(), value=nm, variable=self.direction_var,
                           command=self._dc, bg=hx(BG), fg=hx(PAL["snow_mid"]),
                           activebackground=hx(BG), activeforeground=hx(PAL["snow"]),
                           selectcolor=hx(PAL["snow_far"]), highlightthickness=0, bd=0,
                           font=("Segoe UI", 9)).pack(side="left", padx=1)
        self._chk(sn, "Snowfall", "snow_on")
        self._chk(sn, "Snow settles", "accumulate")

        fi = self._sx(bd, "Fire and light")
        self._sld(fi, "Campfire", "fire", 0.0, 3.0, 0.1, "{:.1f}")
        self._sld(fi, "Fireflies", "flies", 0.0, 3.0, 0.1, "{:.1f}")
        self._chk(fi, "Warm glow", "glow")

        sc = self._sx(bd, "Scene")
        self._chk(sc, "Tree sway", "sway")
        fg = tk.Frame(sc, bg=hx(BG))
        fg.pack(fill="x", pady=(2, 1))
        self._cg(fg, "Seasonal trim", "festive", 0, 0)
        self._cg(fg, "Aurora", "aurora", 0, 1)
        self._cg(fg, "Meteors", "meteors", 1, 0)
        self.cabin_var = tk.BooleanVar(value=ty(app.settings.get("cabin", True), True))
        cr = tk.Frame(sc, bg=hx(BG))
        cr.pack(fill="x", pady=(2, 0))
        tk.Checkbutton(cr, text="Cabin", variable=self.cabin_var, command=self._cc,
                       bg=hx(BG), fg=hx(PAL["snow_mid"]), activebackground=hx(BG),
                       activeforeground=hx(PAL["snow"]), selectcolor=hx(PAL["snow_far"]),
                       highlightthickness=0, bd=0, anchor="w",
                       font=("Segoe UI", 9)).pack(side="left")
        self.style_var = tk.StringVar(
            value="Cabin: " + CSTYLE_LBL.get(str(app.settings.get("cabin_style")
                                                 or "classic"), "classic"))
        tk.Label(cr, textvariable=self.style_var, anchor="w", bg=hx(BG),
                 fg=hx(PAL["snow_mid"]), font=("Segoe UI", 9)).pack(side="left", padx=(10, 4))
        self._bt(cr, "Next style", self._nc).pack(side="left")
        rw = tk.Frame(sc, bg=hx(BG))
        rw.pack(fill="x", pady=(6, 0))
        self._bt(rw, "Next preset", self._np).pack(side="left")
        self._bt(rw, "Forest type", self._nf).pack(side="left", padx=(6, 0))
        self._bt(rw, "Save look...", self.app.apr).pack(side="left", padx=(6, 0))
        self._bt(rw, "Close", self.ds, primary=True).pack(side="right")

        self.bind("<Escape>", lambda _e: self.ds())
        self.protocol("WM_DELETE_WINDOW", self.ds)
        self.update_idletasks()
        w = self.winfo_reqwidth()
        h = self.winfo_reqheight()
        if app.wallpaper:
            x = (self.winfo_screenwidth() - w) // 2
            y = (self.winfo_screenheight() - h) // 2
        else:
            x = app.root.winfo_rootx() + (app.root.winfo_width() - w) // 2
            y = app.root.winfo_rooty() + (app.root.winfo_height() - h) // 2
        self.geometry("+%d+%d" % (max(0, x), max(0, y)))
        self.after(10, self._fc)

    def _sx(self, parent, title):
        f = tk.LabelFrame(parent, text=" " + title + " ", bg=hx(BG), fg=hx(PAL["bar_fg"]),
                          bd=0, highlightthickness=0, font=("Segoe UI", 9, "bold"))
        f.pack(fill="x", pady=(3, 4))
        return f

    def _sld(self, parent, label, key, lo, hi, stp, fmt):
        rw = tk.Frame(parent, bg=hx(BG))
        rw.pack(fill="x", pady=1)
        tk.Label(rw, text=label, width=10, anchor="w", bg=hx(BG),
                 fg=hx(PAL["snow_mid"]), font=("Segoe UI", 9)).pack(side="left")
        cur = float(self.app.settings[key])
        v = tk.DoubleVar(value=cur)
        sh = tk.StringVar(value=fmt.format(cur))
        tk.Scale(rw, from_=lo, to=hi, resolution=stp, orient="horizontal",
                 showvalue=False, variable=v, length=175, bg=hx(BG),
                 fg=hx(PAL["snow_mid"]), activebackground=hx(PAL["panel_edge"]),
                 troughcolor=hx(PAL["panel_edge"]), highlightthickness=0, bd=0,
                 sliderrelief="flat",
                 command=lambda text, k=key: self._slc(k, float(text))).pack(
                     side="left", padx=(4, 4))
        tk.Label(rw, textvariable=sh, width=6, anchor="e", bg=hx(BG),
                 fg=hx(PAL["snow"]), font=("Segoe UI", 9)).pack(side="right")
        self._sl[key] = (v, sh, fmt)

    def _chk(self, parent, label, key):
        v = tk.BooleanVar(value=ty(self.app.settings.get(key, True), True))
        tk.Checkbutton(parent, text=label, variable=v,
                       command=lambda k=key: self._ckc(k), bg=hx(BG),
                       fg=hx(PAL["snow_mid"]), activebackground=hx(BG),
                       activeforeground=hx(PAL["snow"]), selectcolor=hx(PAL["snow_far"]),
                       highlightthickness=0, bd=0, anchor="w",
                       font=("Segoe UI", 9)).pack(fill="x", pady=1)
        self._ck[key] = v

    def _cg(self, parent, label, key, row, col, extra={}):
        v = tk.BooleanVar(value=ty(self.app.settings.get(key, True), True))
        tk.Checkbutton(parent, text=label, variable=v,
                       command=lambda k=key: self._ckc(k), bg=hx(BG),
                       fg=hx(PAL["snow_mid"]), activebackground=hx(BG),
                       activeforeground=hx(PAL["snow"]), selectcolor=hx(PAL["snow_far"]),
                       highlightthickness=0, bd=0, anchor="w",
                       font=("Segoe UI", 9)).grid(row=row, column=col, sticky="w",
                                                  padx=(0, 10))
        self._ck[key] = v

    def _bt(self, parent, text, cmd, primary=False):
        if primary:
            c = dict(bg="#d9e6ec", fg="#0a0f14", activebackground="#ffffff",
                     activeforeground="#0a0f14")
        else:
            c = dict(bg="#1c2732", fg=hx(PAL["snow_mid"]), activebackground="#2a3a47",
                     activeforeground=hx(PAL["snow"]))
        return tk.Button(parent, text=text, command=cmd, relief="flat", bd=0, padx=12,
                         pady=4, cursor="hand2", font=("Segoe UI", 9), **c)

    def _slc(self, key, v):
        self.app.settings[key] = v
        _var, sh, fmt = self._sl[key]
        sh.set(fmt.format(v))
        self.app.apl()

    def _ckc(self, key):
        self.app.settings[key] = bool(self._ck[key].get())
        if key == "festive":
            self.app._rb()
            self.app._so()
        else:
            self.app.apl()

    def _dc(self):
        self.app.sdir(self.direction_var.get())

    def _np(self):
        self.app.cpr()
        self._rf()

    def _nf(self):
        self.app.cft()
        self._rf()

    def _nc(self):
        self.app.ccs()
        self._rf()

    def _cc(self):
        self.app.tcb()
        self._rf()

    def _rf(self):
        for key, (v, sh, fmt) in self._sl.items():
            x = float(self.app.settings[key])
            v.set(x)
            sh.set(fmt.format(x))
        self.direction_var.set(nd(self.app.settings.get("snow_direction", "right")))
        for key, v in self._ck.items():
            v.set(ty(self.app.settings.get(key, True), True))
        self.cabin_var.set(ty(self.app.settings.get("cabin", True), True))
        self.style_var.set("Cabin: " + CSTYLE_LBL.get(
            str(self.app.settings.get("cabin_style") or "classic"), "classic"))

    def _fc(self):
        try:
            self.lift()
            self.focus_force()
        except Exception:
            pass

    def ds(self):
        if not self.winfo_exists():
            return
        if self.app.settings_panel is self:
            self.app.settings_panel = None
        try:
            self.app._sv()
        except Exception:
            pass
        super().destroy()

class Ap:
    def __init__(self, args):
        self.args = args
        _dpi()
        _ton()
        self.user32 = _u()
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg=hx(BG))
        self.root.minsize(420, 260)

        self.views = []
        self.wallpaper_items = []
        self.wallpaper_picker = None
        self.wallpaper = False
        self.wallpaper_span_active = False
        self.wallpaper_debug = bool(getattr(args, "wallpaper_debug", False))
        self.desktop_mode = bool(args.desktop) and not args.wallpaper
        self.chrome = not self.desktop_mode and not self.wallpaper
        self.closed = False
        self.show_help = False

        fps_arg = getattr(args, "fps", None)
        self.config_enabled = not getattr(args, "no_config", False)
        config_arg = getattr(args, "config", None)
        if config_arg:
            config_arg = os.path.expanduser(str(config_arg))
        self.config_path = ((config_arg or cpath()) if self.config_enabled else "")
        saved = lcfg(self.config_path) if self.config_enabled else {}
        if not isinstance(saved, dict):
            saved = {}
        ss = saved.get("settings")
        if not isinstance(ss, dict):
            ss = {}
        self.user_presets = self._lup(saved.get("user_presets"))

        if fps_arg is not None:
            fv = fps_arg
        else:
            fv = saved.get("fps", DEFAULT_FPS)
        try:
            self.base_fps = cl(int(fv), 10, MAX_FPS)
        except (TypeError, ValueError):
            self.base_fps = DEFAULT_FPS
        self.target_fps = self.base_fps
        self.fps = self.base_fps
        self.quality = 0
        self.render_ms_avg = 8.0
        self.slow_since = None
        self.fast_since = None
        self.quality_cooldown = 0.0

        seed_arg = getattr(args, "seed", None)
        try:
            self.seed = int(seed_arg) if seed_arg is not None else int(saved.get("seed"))
        except (TypeError, ValueError):
            self.seed = 0
        if self.seed < 1:
            self.seed = random.SystemRandom().randrange(1, 1000000)

        preset_arg = getattr(args, "preset", None)
        if preset_arg is not None:
            self.preset_index = self._pi(preset_arg)
        else:
            self.preset_index = self._spi(saved.get("preset"))
        self.settings = self._pst(self.preset_index)
        self.settings["paused"] = False
        self.settings.setdefault("snow_on", True)
        self.settings.setdefault("snow_direction", "right")
        self.settings.setdefault("accumulate", True)
        self.settings["layout"] = "random" if seed_arg is not None else "reference"
        self.settings.setdefault("forest_type", "matched")
        self.settings.setdefault("cabin", True)
        self.settings.setdefault("cabin_style", "classic")
        self.settings.setdefault("festive", False)
        self.settings.setdefault("aurora", True)
        self.settings.setdefault("meteors", True)
        self.wallpaper_target = str(saved.get("wallpaper_target") or "all")
        self.wallpaper_span = (bool(getattr(args, "wallpaper_span", False))
                               or ty(saved.get("wallpaper_span", False), False))
        self._save_job = None
        self._config_ready = False
        self.settings_panel = None
        if self.config_enabled:
            self._lsv(ss, preset_arg is not None, seed_arg is not None)
            if preset_arg is not None:
                self.settings.update(self._pst(self.preset_index))
                self.settings["paused"] = False

        self.last = time.perf_counter()
        self.fps_time = self.last
        self.fps_frames = 0
        self.tick_job = None
        self.watch_job = None
        self.start_job = None
        self.hot_quit = False
        self.hot_toggle = False
        self.hot_help = False
        self.hot_settings = False

        self.span_var = tk.BooleanVar(value=self.wallpaper_span)
        self._mn()

        self.root.protocol("WM_DELETE_WINDOW", self.qt)
        self.root.bind("<KeyPress>", self.ok)
        self.root.bind("<Button-3>", self._cx)

        if not self.desktop_mode and not self.args.wallpaper:
            self._gm()
        elif self.desktop_mode:
            self.root.overrideredirect(True)
            self.root.attributes("-topmost", False)
        else:
            self.root.withdraw()

        self._config_ready = True
        self.start_job = self.root.after(70, self._go)

    def _mn(self):
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Pause / resume", command=self.tpa)
        self.menu.add_command(label="Scene settings...", command=self._st)
        self.menu.add_command(label="Fullscreen", command=self.tfs)
        self.menu.add_command(label="Desktop overlay", command=self.tdsk)
        self.menu.add_command(label="Toggle tree sway", command=self.tsw)
        self.menu.add_command(label="Toggle snowfall", command=self.tsn)
        self.menu.add_command(label="Toggle snow build-up", command=self.tac)
        self.menu.add_command(label="Cycle snow direction", command=self.cdir)

        self.wallpaper_menu = tk.Menu(self.menu, tearoff=0)
        self.wallpaper_menu.add_command(label="Choose monitors...", command=self.pmn)
        self.wallpaper_menu.add_separator()
        self.wallpaper_menu.add_command(label="All monitors", command=lambda: self.twl("all"))
        self.wallpaper_menu.add_command(label="Primary monitor",
                                        command=lambda: self.twl("primary"))
        self.wallpaper_menu.add_separator()
        self.wallpaper_menu.add_checkbutton(label="One scene across monitors",
                                            variable=self.span_var, command=self.tsp)
        self.menu.add_cascade(label="Set as wallpaper", menu=self.wallpaper_menu)

        self.menu.add_separator()
        self.menu.add_command(label="Next preset", command=self.cpr)
        self.menu.add_command(label="Save current look...", command=self.apr)
        self.menu.add_command(label="New forest", command=self.rsd)
        self.menu.add_command(label="Cycle forest type", command=self.cft)
        self.menu.add_command(label="Cycle cabin style", command=self.ccs)
        self.menu.add_command(label="Toggle seasonal trim", command=lambda: self.tfl("festive"))
        self.menu.add_command(label="Toggle cabin", command=self.tcb)
        if os.name == "nt":
            self.menu.add_command(label="Create desktop shortcuts...", command=self.dsc)
        self.menu.add_separator()
        self.menu.add_command(label="Quit", command=self.qt)

    def _dl(self, *parts):
        if self.wallpaper_debug:
            print("[wallpaper]", *parts, flush=True)

    def _prs(self):
        return list(PRES) + list(self.user_presets)

    def cp(self):
        return self._prs()[self.preset_index]

    def _pi(self, name):
        if not name:
            return 0
        want = str(name).strip().lower()
        for i, p in enumerate(self._prs()):
            if str(p["name"]).lower() == want:
                return i
        raise SystemExit("Unknown preset %r. Choose from: %s" % (
            name, ", ".join(p["name"] for p in self._prs())))

    def _pst(self, idx):
        p = self._prs()[idx]
        d = {"speed": p["speed"], "wind": p["wind"], "snow": p["snow"],
             "fire": p["fire"], "flies": p["flies"], "glow": p["glow"],
             "sway": p["sway"], "forest": p.get("forest", "dense")}
        for k in ("cabin", "cabin_style", "festive", "aurora", "meteors",
                  "forest_type", "snow_on", "accumulate", "snow_direction"):
            if k in p:
                d[k] = p[k]
        return d

    def _spi(self, name):
        if not name:
            return 0
        want = str(name).strip().lower()
        for i, p in enumerate(self._prs()):
            if str(p["name"]).lower() == want:
                return i
        return 0

    def _lup(self, raw):
        prs = []
        if not isinstance(raw, list):
            return prs
        base = {"speed": 1.0, "wind": 2.0, "snow": 3.0, "fire": 3.4, "flies": 0.6,
                "glow": True, "sway": True, "forest": "dense", "cabin": True,
                "cabin_style": "classic", "festive": False, "aurora": True,
                "meteors": True, "forest_type": "matched", "snow_on": True,
                "accumulate": True, "snow_direction": "right"}
        rsv = {p["name"].lower() for p in PRES}
        for it in raw[:40]:
            if not isinstance(it, dict):
                continue
            nm = str(it.get("name") or "").strip()[:24]
            if (not nm or nm.lower() in rsv
                    or any(nm.lower() == p["name"].lower() for p in prs)):
                continue
            d = dict(base)
            for k, lo, hi in (("speed", 0.1, 4.0), ("wind", -10.0, 10.0),
                              ("snow", 0.0, 10.0), ("fire", 0.0, 3.0),
                              ("flies", 0.0, 3.0)):
                try:
                    d[k] = cl(float(it.get(k, base[k])), lo, hi)
                except (TypeError, ValueError):
                    pass
            for k in ("glow", "sway", "cabin", "festive", "aurora", "meteors",
                      "snow_on", "accumulate"):
                if k in it:
                    d[k] = ty(it[k], base[k])
            fo = str(it.get("forest") or "").lower()
            if fo in ("dense", "legacy"):
                d["forest"] = fo
            ft = str(it.get("forest_type") or "").lower()
            if ft in FTYPES:
                d["forest_type"] = ft
            st = str(it.get("cabin_style") or "").lower()
            if st in CSTYLES:
                d["cabin_style"] = st
            if it.get("snow_direction") is not None:
                d["snow_direction"] = nd(it["snow_direction"])
            d["name"] = nm
            d["user"] = True
            prs.append(d)
        return prs

    def _lsv(self, d, ep, es):
        if not ep:
            for k, lo, hi in (("speed", 0.1, 4.0), ("wind", -10.0, 10.0),
                              ("snow", 0.0, 10.0), ("fire", 0.0, 3.0),
                              ("flies", 0.0, 3.0)):
                try:
                    self.settings[k] = cl(float(d[k]), lo, hi)
                except (KeyError, TypeError, ValueError):
                    pass
            for k in ("glow", "sway"):
                if k in d:
                    self.settings[k] = ty(d[k], self.settings[k])
        if "snow_direction" in d:
            self.settings["snow_direction"] = nd(d["snow_direction"])
        if "snow_on" in d:
            self.settings["snow_on"] = ty(d["snow_on"], True)
        if "accumulate" in d:
            self.settings["accumulate"] = ty(d["accumulate"], True)
        fo = str(d.get("forest") or "").lower()
        if fo in ("dense", "legacy"):
            self.settings["forest"] = fo
        ly = str(d.get("layout") or "").lower()
        if not es and ly in ("reference", "random"):
            self.settings["layout"] = ly
        ft = str(d.get("forest_type") or "").lower()
        if ft in FTYPES:
            self.settings["forest_type"] = ft
        if "cabin" in d:
            self.settings["cabin"] = ty(d["cabin"], True)
        st = str(d.get("cabin_style") or "").lower()
        if st in CSTYLES:
            self.settings["cabin_style"] = st
        for k in ("festive", "aurora", "meteors"):
            if k in d:
                self.settings[k] = ty(d[k], self.settings.get(k, True))

    def _so(self):
        # debounce writes
        if not self.config_enabled or not self._config_ready:
            return
        if self._save_job is not None:
            try:
                self.root.after_cancel(self._save_job)
            except Exception:
                pass
        self._save_job = self.root.after(450, self._sv)

    def _sv(self):
        self._save_job = None
        if not self.config_enabled:
            return
        d = {
            "version": SETTINGS_VERSION,
            "preset": self._prs()[self.preset_index]["name"],
            "seed": self.seed,
            "fps": self.base_fps,
            "wallpaper_target": self.wallpaper_target,
            "wallpaper_span": bool(self.wallpaper_span),
            "user_presets": self.user_presets,
            "settings": {
                "speed": round(float(self.settings["speed"]), 3),
                "wind": round(float(self.settings["wind"]), 3),
                "snow": round(float(self.settings["snow"]), 3),
                "snow_on": bool(self.settings.get("snow_on", True)),
                "snow_direction": nd(self.settings.get("snow_direction", "right")),
                "accumulate": bool(self.settings.get("accumulate", True)),
                "fire": round(float(self.settings["fire"]), 3),
                "flies": round(float(self.settings["flies"]), 3),
                "glow": bool(self.settings["glow"]),
                "sway": bool(self.settings["sway"]),
                "forest": self.settings.get("forest", "dense"),
                "layout": self.settings.get("layout", "reference"),
                "forest_type": self.settings.get("forest_type", "matched"),
                "cabin": bool(self.settings.get("cabin", True)),
                "cabin_style": self.settings.get("cabin_style", "classic"),
                "festive": bool(self.settings.get("festive", False)),
                "aurora": bool(self.settings.get("aurora", True)),
                "meteors": bool(self.settings.get("meteors", True)),
            },
        }
        scfg(self.config_path, d)

    def _gm(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w = self.args.width or max(640, int(sw * 0.78))
        h = self.args.height or max(420, int(sh * 0.78))
        w = min(w, sw - 60)
        h = min(h, sh - 80)
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2 - 30)
        self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))

    def _clr(self):
        for v in self.views:
            if v.window is not self.root:
                try:
                    v.window.destroy()
                except Exception:
                    pass
            else:
                v.ds()
        self.views = []

    def _av(self, window, width, height, chrome, show_hint=True):
        v = Vw(self, window, max(60, int(width)), max(60, int(height)), chrome,
               self.seed + len(self.views) * 7919, show_hint)
        self.views.append(v)
        return v

    def apl(self):
        pr = self._prs()[self.preset_index]
        scs = self._scn()
        for s in scs:
            s.speed = cl(float(self.settings["speed"]), 0.1, 4.0)
            s.wind = cl(float(self.settings["wind"]), -10.0, 10.0)
            s.firelv = cl(float(self.settings["fire"]), 0.0, 3.0)
            s.flylv = cl(float(self.settings["flies"]), 0.0, 3.0)
            s.glowon = bool(self.settings["glow"])
            s.swayon = bool(self.settings["sway"])
            s.snow_on = bool(self.settings.get("snow_on", True))
            s.accumulate = ty(self.settings.get("accumulate", True), True)
            s.sdir(self.settings.get("snow_direction", "right"))
            s.paused = bool(self.settings["paused"])
            s.preset_name = pr["name"]
            s.cabin_style = self.settings.get("cabin_style", "classic")
            s.festive_on = bool(self.settings.get("festive", False))
            s.aurora_on = bool(self.settings.get("aurora", True))
            s.meteors_on = bool(self.settings.get("meteors", True))
            s.ssn(self.settings["snow"])
            s.sfl(self.settings["flies"])
        self._arnd(scs)
        self._so()

    def _arnd(self, scs):
        # keep the random wave in step across monitors
        if self.settings.get("snow_direction") != "random" or not scs:
            return
        rf = scs[0]
        wv = rf.t * RAND_RATE + rf.snow_dir_phase
        for s in scs:
            s.snow_dir_phase = (wv - s.t * RAND_RATE) % math.tau

    def _go(self):
        self.start_job = None
        if self.closed:
            return
        self.root.update_idletasks()
        if self.args.wallpaper:
            self.twl(self.args.wallpaper)
        elif self.desktop_mode:
            self.tds()
        else:
            self.root.focus_set()
            w = max(320, self.root.winfo_width())
            h = max(240, self.root.winfo_height())
            self._av(self.root, w, h, chrome=True)
        self.apl()
        self.last = time.perf_counter()
        self.tick_job = self.root.after(1, self._tc)
        self.watch_job = self.root.after(2500, self._wt)

    def _scn(self):
        if not self.wallpaper:
            return [v.scene for v in list(self.views)]
        scs = []
        seen = set()
        for s, _f in list(self.wallpaper_items):
            if id(s) not in seen:
                seen.add(id(s))
                scs.append(s)
        return scs

    def _dw(self):
        gp = {}
        for s, f in list(self.wallpaper_items):
            gp.setdefault(id(s), (s, []))[1].append(f)
        for s, fs in gp.values():
            s.fps = self.fps
            s.target_fps = self.target_fps
            s.show_help = self.show_help
            try:
                fr = s.rnd(self.quality)
            except Exception:
                continue
            for f in fs:
                try:
                    f.show(fr, getattr(f, "crop", None))
                except Exception:
                    pass

    def _dv(self):
        for v in list(self.views):
            try:
                v.rnd(self.quality)
            except Exception:
                pass

    def _tc(self):
        if self.closed:
            return
        now = time.perf_counter()
        dt = min(0.2, now - self.last)
        self.last = now
        if self.user32 is not None:
            self._hk()
        scs = self._scn()
        if not self.settings["paused"]:
            for s in scs:
                s.up(dt)
        if self.wallpaper:
            self._hw()

        t0 = time.perf_counter()
        if self.wallpaper:
            self._dw()
        else:
            self._dv()
        renderMs = (time.perf_counter() - t0) * 1000.0

        self.fps_frames += 1
        sp = now - self.fps_time
        if sp >= 1.0:
            self.fps = max(1, int(round(self.fps_frames / sp)))
            self.fps_frames = 0
            self.fps_time = now
        self._ad(renderMs)

        tot = (time.perf_counter() - now) * 1000.0
        dl = int(max(1.0, 1000.0 / max(1, self.target_fps) - tot))
        self.tick_job = self.root.after(dl, self._tc)

    def _hw(self):
        if getattr(self, "wallpaper_span_active", False):
            for s, _f in self.wallpaper_items:
                s.handoffs.clear()
            return
        if len(self.wallpaper_items) < 2:
            for s, _f in self.wallpaper_items:
                s.handoffs.clear()
            return
        its = sorted(self.wallpaper_items, key=lambda q: q[1].m.get("x", 0))
        hnd([s for s, _f in its])

    def _ad(self, render_ms):
        self.render_ms_avg = self.render_ms_avg * 0.90 + render_ms * 0.10
        now = time.perf_counter()
        bg = 1000.0 / max(1, self.target_fps)
        if now < self.quality_cooldown:
            return
        if self.render_ms_avg > bg * 0.80:
            if self.slow_since is None:
                self.slow_since = now
            self.fast_since = None
            if now - self.slow_since > 2.5 and self.quality < 3:
                self.quality += 1
                self._ffq()
                self.render_ms_avg = bg * 0.65
                self.slow_since = None
                self.quality_cooldown = now + 12.0
        elif self.render_ms_avg < bg * 0.48:
            self.slow_since = None
            if self.fast_since is None:
                self.fast_since = now
            if now - self.fast_since > 8.0 and self.quality > 0:
                self.quality -= 1
                self._ffq()
                self.fast_since = None
                self.quality_cooldown = now + 20.0
        else:
            self.slow_since = None
            self.fast_since = None

    def _ffq(self):
        fct = (1.0, 0.90, 0.78, 0.62)[self.quality]
        fl = min(MIN_FPS, self.base_fps)
        self.target_fps = max(fl, int(round(self.base_fps * fct)))
        self.target_fps = min(self.target_fps, self.base_fps)

    def _wt(self):
        if self.closed:
            return
        if self.desktop_mode and self.views:
            w = self.root.winfo_screenwidth()
            h = self.root.winfo_screenheight()
            s = self.views[0].scene
            if abs(w - s.W) > 4 or abs(h - s.H) > 4:
                self.root.geometry("%dx%d+0+0" % (w, h))
                self.root.update_idletasks()
                self.views[0].rb(width=w, height=h)
                try:
                    self._pn()
                except Exception:
                    pass
        self.watch_job = self.root.after(2500, self._wt)

    def tdsk(self):
        if self.wallpaper:
            self.fwl()
        elif self.desktop_mode:
            self.fds()
        else:
            self.tds()

    def tds(self):
        if self.wallpaper:
            self.fwl()
        self._clr()
        self.desktop_mode = True
        self.chrome = False
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", False)
        w = self.root.winfo_screenwidth()
        h = self.root.winfo_screenheight()
        self.root.geometry("%dx%d+0+0" % (w, h))
        self.root.update_idletasks()
        self._av(self.root, w, h, chrome=False, show_hint=False)
        self.root.bind("<FocusOut>", self._ls)
        self.root.after(120, self._pn)

    def fds(self):
        self.desktop_mode = False
        self.chrome = True
        self.root.unbind("<FocusOut>")
        self.root.overrideredirect(False)
        self.root.attributes("-fullscreen", False)
        self._clr()
        self._gm()
        self.root.deiconify()
        self.root.update_idletasks()
        self._av(self.root, max(320, self.root.winfo_width()),
                 max(240, self.root.winfo_height()), chrome=True, show_hint=False)
        self.root.focus_set()

    def twl(self, target="all"):
        if self.user32 is None:
            return False
        if self.wallpaper:
            self._kwl()
        self._clr()
        self.desktop_mode = False
        self.chrome = False
        self.show_help = False
        self.wallpaper_items = []
        self.wallpaper_span_active = False
        try:
            self.root.unbind("<FocusOut>")
            self.root.attributes("-topmost", False)
            self.root.overrideredirect(False)
        except Exception:
            pass

        try:
            ms = _pm(target, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        except Exception:
            ms = []
        wks = _fh(getattr(self, "wallpaper_debug", False))
        self._dl("monitors", ms)
        self._dl("workers", [hex(w) for w in wks])

        sfs = []
        for m in ms:
            od = sorted(wks, key=lambda w: (not _cv(w, m), -_ar(w)))
            for wk in od:
                try:
                    f = wsurf(wk, m)
                except Exception as e:
                    self._dl("monitor", m["index"], "worker", hex(wk),
                             "surface failed", repr(e))
                    continue
                f.crop = None
                sfs.append((m["index"], m, f))
                self._dl("monitor", m["index"], "worker", hex(wk), "surface",
                         hex(f.hwnd), "covers", _cv(wk, m))
                break
            else:
                self._dl("monitor", m["index"], "failed")

        its = []
        span_used = False
        if self.wallpaper_span and len(sfs) > 1:
            lf, tp, ww, wh = self._sg([m for _i, m, _s in sfs])
            try:
                s = Scn(ww, wh, chrome=False, seed=self.seed, preset=self.preset_index,
                        settings=self.settings, show_hint=False,
                        target_fps=self.target_fps, preset_data=self.cp())
            except Exception as e:
                self._dl("span scene failed", repr(e))
            else:
                s.fps = self.fps
                s.target_fps = self.target_fps
                s.hint_until = 0.0
                for _i, m, f in sfs:
                    f.crop = (m["x"] - lf, m["y"] - tp, m["x"] - lf + m["w"],
                              m["y"] - tp + m["h"])
                    its.append((s, f))
                span_used = True
                self._dl("span", (lf, tp, ww, wh))

        if not its:
            for idx, m, f in sfs:
                try:
                    s = Scn(m["w"], m["h"], chrome=False, seed=self.seed + idx * 7919,
                            preset=self.preset_index, settings=self.settings,
                            show_hint=False, target_fps=self.target_fps,
                            preset_data=self.cp())
                except Exception as e:
                    f.ds()
                    self._dl("monitor", m["index"], "scene failed", repr(e))
                    continue
                s.fps = self.fps
                s.target_fps = self.target_fps
                s.hint_until = time.monotonic() + 9.0
                its.append((s, f))

        if its:
            self.wallpaper_items = its
            self.wallpaper = True
            self.wallpaper_span_active = span_used
            for s, _f in its:
                s.snow_handoff = (not span_used) and len(its) > 1
            if not span_used:
                self._arnd([s for s, _f in its])
            self.wallpaper_target = str(target)
            self._so()
            try:
                self.root.withdraw()
            except Exception:
                pass
            _rh([f.wk for _s, f in its])
            self._dl("visible", True)
            return True

        # nothing worked, back to a window
        self.wallpaper = False
        self.wallpaper_span_active = False
        self.chrome = True
        self.wallpaper_items = []
        try:
            self.root.deiconify()
            self.root.overrideredirect(False)
        except Exception:
            pass
        self._gm()
        self.root.update_idletasks()
        self._av(self.root, max(320, self.root.winfo_width()),
                 max(240, self.root.winfo_height()), chrome=True)
        self._dl("failed, returned to window")
        return False

    def _kwl(self):
        wks = []
        for _s, f in self.wallpaper_items:
            wks.append(f.wk)
            try:
                f.ds()
            except Exception:
                pass
        self.wallpaper_items = []
        self.wallpaper = False
        self.wallpaper_span_active = False
        _rh(wks)
        if wks:
            rwall()

    def fwl(self):
        if not self.wallpaper:
            return
        self._kwl()
        self.show_help = False
        self.chrome = True
        try:
            self.root.deiconify()
            self.root.overrideredirect(False)
            self.root.attributes("-topmost", False)
        except Exception:
            pass
        self._gm()
        self.root.update_idletasks()
        try:
            self.root.lift()
        except Exception:
            pass
        self._av(self.root, max(320, self.root.winfo_width()),
                 max(240, self.root.winfo_height()), chrome=True, show_hint=False)
        self.root.focus_set()

    def _pn(self):
        if self.user32 is None:
            return
        try:
            w = _thw(self.root)
            self.user32.SetWindowPos(w, HWND_BOTTOM, 0, 0, 0, 0,
                                     SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
        except Exception:
            pass

    def _ls(self, _ev):
        if self.desktop_mode:
            self.root.after(350, self._pn)

    def tfs(self):
        if self.wallpaper:
            self.fwl()
            return
        if self.desktop_mode:
            self.fds()
            return
        try:
            cur = bool(self.root.attributes("-fullscreen"))
            self.root.attributes("-fullscreen", not cur)
        except Exception:
            pass

    def _hk(self):
        # polled, tk has no global hotkeys
        try:
            u = self.user32
            ctrl = bool(u.GetAsyncKeyState(0x11) & 0x8000)
            alt = bool(u.GetAsyncKeyState(0x12) & 0x8000)
            qd = ctrl and alt and bool(u.GetAsyncKeyState(0x51) & 0x8000)
            td = ctrl and alt and bool(u.GetAsyncKeyState(0x57) & 0x8000)
            sd = ctrl and alt and bool(u.GetAsyncKeyState(0x4F) & 0x8000)
            hd = bool(u.GetAsyncKeyState(0x48) & 0x8000)
        except Exception:
            return
        if qd and not self.hot_quit:
            self.qt()
        if td and not self.hot_toggle:
            if self.wallpaper:
                self.fwl()
            elif self.desktop_mode:
                self.fds()
        if sd and not self.hot_settings:
            self._st()
        if hd and not self.hot_help and self.wallpaper and self._dfc():
            self.show_help = not self.show_help
        self.hot_quit = qd
        self.hot_toggle = td
        self.hot_settings = sd
        self.hot_help = hd

    def _dfc(self):
        u = self.user32
        if u is None:
            return False
        try:
            w = u.GetForegroundWindow()
            if not w:
                return False
            b = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(w, b, 64)
            if b.value in ("Progman", "WorkerW"):
                return True
            p = u.GetParent(w)
            if p:
                u.GetClassNameW(p, b, 64)
                return b.value in ("Progman", "WorkerW")
        except Exception:
            pass
        return False

    def dsc(self):
        from tkinter import messagebox
        parent = self.settings_panel or self.root
        lifted = False
        if self.desktop_mode:
            try:
                self.root.attributes("-topmost", True)
                lifted = True
            except Exception:
                pass
        try:
            created, failed, errors = mksc()
            if errors:
                messagebox.showerror(APP_NAME, "\n".join(errors), parent=parent)
                return
            if not created:
                messagebox.showerror(APP_NAME, "Desktop shortcuts could not be created.\n\n"
                                     + "\n".join(failed), parent=parent)
                return
            lns = ["Shortcuts are on your desktop:", ""]
            lns += ["  " + os.path.splitext(os.path.basename(p))[0] for p in created]
            lns += ["", "Double-click one to start that mode."]
            if failed:
                lns += ["", "Could not create: " + ", ".join(failed)]
            messagebox.showinfo(APP_NAME, "\n".join(lns), parent=parent)
        finally:
            if lifted:
                try:
                    self.root.attributes("-topmost", False)
                    self._pn()
                except Exception:
                    pass

    def _cx(self, ev):
        try:
            self.menu.tk_popup(ev.x_root, ev.y_root)
        finally:
            try:
                self.menu.grab_release()
            except Exception:
                pass

    def _st(self):
        if self.settings_panel is not None:
            try:
                self.settings_panel.lift()
                self.settings_panel.focus_force()
            except Exception:
                self.settings_panel = None
            return
        self.settings_panel = cpanel(self)

    @staticmethod
    def _sg(ms):
        lf = min(int(m["x"]) for m in ms)
        tp = min(int(m["y"]) for m in ms)
        rt = max(int(m["x"]) + int(m["w"]) for m in ms)
        bt = max(int(m["y"]) + int(m["h"]) for m in ms)
        return lf, tp, max(1, rt - lf), max(1, bt - tp)

    def _smn(self, ms):
        spec = (self.wallpaper_target or "all").strip().lower()
        if spec in ("all", "every", "*"):
            return set(range(1, len(ms) + 1))
        if spec in ("primary", "main"):
            return {i for i, m in enumerate(ms, 1) if m["primary"]}
        wn = set()
        for pt in spec.replace(" ", "").split(","):
            try:
                wn.add(int(pt))
            except ValueError:
                pass
        return wn

    def pmn(self):
        if self.wallpaper:
            return
        if self.wallpaper_picker is not None:
            try:
                self.wallpaper_picker.lift()
                self.wallpaper_picker.focus_force()
            except Exception:
                self.wallpaper_picker = None
            return
        self.wallpaper_picker = mpick(self)

    def tsw(self):
        self.settings["sway"] = not self.settings["sway"]
        self.apl()

    def tsn(self):
        self.settings["snow_on"] = not self.settings.get("snow_on", True)
        self.apl()

    def tac(self):
        self.settings["accumulate"] = not self.settings.get("accumulate", True)
        self.apl()

    def sdir(self, v):
        self.settings["snow_direction"] = nd(v)
        self.apl()

    def cdir(self):
        cur = nd(self.settings.get("snow_direction", "right"))
        self.sdir(SDIRS[(SDIRS.index(cur) + 1) % len(SDIRS)])

    def tpa(self):
        self.settings["paused"] = not self.settings["paused"]
        for s in self._scn():
            s.paused = self.settings["paused"]

    def spr(self, name):
        name = str(name or "").strip()[:24]
        if not name:
            return False
        if any(name.lower() == p["name"].lower() for p in PRES):
            return False
        d = {k: self.settings.get(k) for k in
             ("speed", "wind", "snow", "fire", "flies", "glow", "sway", "forest",
              "forest_type", "cabin", "cabin_style", "festive", "aurora", "meteors",
              "snow_on", "accumulate", "snow_direction")}
        d["name"] = name
        d["user"] = True
        ex = next((p for p in self.user_presets if p["name"].lower() == name.lower()), None)
        if ex is not None:
            ex.update(d)
            off = self.user_presets.index(ex)
        else:
            self.user_presets.append(d)
            off = len(self.user_presets) - 1
        self.preset_index = len(PRES) + off
        self.apl()
        self._so()
        return True

    def apr(self):
        from tkinter import messagebox, simpledialog
        parent = self.settings_panel or self.root
        name = simpledialog.askstring("Save look", "Name this preset:", parent=parent)
        if name is None:
            return
        if not name.strip():
            return
        if any(name.strip().lower() == p["name"].lower() for p in PRES):
            messagebox.showinfo("Save look", "That name belongs to a built-in preset.",
                                parent=parent)
            return
        if self.spr(name):
            if self.settings_panel is not None:
                self.settings_panel._rf()
        else:
            messagebox.showinfo("Save look", "Could not save that preset.", parent=parent)

    def ccs(self):
        cur = str(self.settings.get("cabin_style") or "classic").lower()
        if cur not in CSTYLES:
            cur = "classic"
        self.settings["cabin_style"] = CSTYLES[(CSTYLES.index(cur) + 1) % len(CSTYLES)]
        self._rb()
        self._so()

    def tfl(self, key):
        self.settings[key] = not ty(self.settings.get(key, True), True)
        if key == "festive":
            self._rb()
        else:
            self.apl()
        self._so()

    def tsp(self):
        self.wallpaper_span = bool(self.span_var.get())
        if self.wallpaper:
            self.twl(self.wallpaper_target)
        self._so()

    def cpr(self):
        prs = self._prs()
        self.preset_index = (self.preset_index + 1) % len(prs)
        self.settings.update(self._pst(self.preset_index))
        self.apl()
        self._rb()

    def _rb(self):
        if self.wallpaper:
            if getattr(self, "wallpaper_span_active", False):
                ms = [f.m for _s, f in self.wallpaper_items]
                if not ms:
                    return
                lf, tp, ww, wh = self._sg(ms)
                try:
                    s = Scn(ww, wh, chrome=False, seed=self.seed, preset=self.preset_index,
                            settings=self.settings, show_hint=False,
                            target_fps=self.target_fps, preset_data=self.cp())
                except Exception:
                    return
                s.fps = self.fps
                s.target_fps = self.target_fps
                s.snow_handoff = False
                self.wallpaper_items = [(s, f) for _o, f in self.wallpaper_items]
                return
            its = []
            for idx, (old, f) in enumerate(self.wallpaper_items):
                m = f.m
                try:
                    s = Scn(m["w"], m["h"], chrome=False, seed=self.seed + idx * 7919,
                            preset=self.preset_index, settings=self.settings,
                            show_hint=False, target_fps=self.target_fps,
                            preset_data=self.cp())
                    s.fps = self.fps
                    its.append((s, f))
                except Exception:
                    its.append((old, f))
            self.wallpaper_items = its
            for s, _f in its:
                s.snow_handoff = len(its) > 1
            self._arnd([s for s, _f in its])
            return
        for idx, v in enumerate(self.views):
            try:
                v.rb(seed=self.seed + idx * 7919)
            except Exception:
                pass

    def rsd(self):
        self.seed = random.SystemRandom().randrange(1, 1000000)
        self.settings["layout"] = "random"
        self.show_help = False
        self._rb()
        self._so()

    def cft(self):
        cur = str(self.settings.get("forest_type") or "matched").lower()
        if cur not in FTYPES:
            cur = "matched"
        self.settings["forest_type"] = FTYPES[(FTYPES.index(cur) + 1) % len(FTYPES)]
        self._rb()
        self._so()

    def tcb(self):
        self.settings["cabin"] = not ty(self.settings.get("cabin", True), True)
        self._rb()
        self._so()

    def ok(self, ev):
        k = ev.keysym
        if k in ("Escape", "q", "Q"):
            self.qt()
            return
        if k == "space":
            self.tpa()
            return
        if k == "F11":
            self.tfs()
            return
        if k in ("d", "D"):
            self.tdsk()
            return
        if k in ("b", "B"):
            if self.wallpaper:
                self.fwl()
            else:
                self.twl("all")
            return
        if k in ("m", "M"):
            self.pmn()
            return
        if k in ("h", "H"):
            self.show_help = not self.show_help
            return
        if k in ("o", "O"):
            self._st()
            return
        if k in ("p", "P"):
            self.cpr()
            return
        if k in ("r", "R"):
            self.rsd()
            return
        if k in ("f", "F"):
            self.cft()
            return
        if k in ("l", "L"):
            self.tcb()
            return
        if k in ("k", "K"):
            self.ccs()
            return
        if k in ("j", "J"):
            self.tfl("festive")
            return
        st = self.settings
        if k in ("plus", "equal", "KP_Add"):
            st["speed"] = cl(st["speed"] + 0.1, 0.1, 4.0)
        elif k in ("minus", "KP_Subtract"):
            st["speed"] = cl(st["speed"] - 0.1, 0.1, 4.0)
        elif k == "w":
            st["wind"] = cl(st["wind"] - 0.5, -10.0, 10.0)
        elif k == "W":
            st["wind"] = cl(st["wind"] + 0.5, -10.0, 10.0)
        elif k == "s":
            st["snow"] = cl(st["snow"] - 0.3, 0.0, 10.0)
        elif k == "S":
            st["snow"] = cl(st["snow"] + 0.3, 0.0, 10.0)
        elif k == "c":
            st["fire"] = cl(st["fire"] - 0.2, 0.0, 3.0)
        elif k == "C":
            st["fire"] = cl(st["fire"] + 0.2, 0.0, 3.0)
        elif k == "v":
            st["flies"] = cl(st["flies"] - 0.2, 0.0, 3.0)
        elif k == "V":
            st["flies"] = cl(st["flies"] + 0.2, 0.0, 3.0)
        elif k == "g":
            st["glow"] = not st["glow"]
        elif k in ("t", "T"):
            st["sway"] = not st["sway"]
        elif k in ("n", "N"):
            st["snow_on"] = not st.get("snow_on", True)
        elif k in ("a", "A"):
            st["accumulate"] = not st.get("accumulate", True)
        elif k in ("x", "X"):
            self.cdir()
            return
        else:
            return
        self.apl()

    def qt(self):
        if self.closed:
            return
        if self._save_job is not None:
            try:
                self.root.after_cancel(self._save_job)
            except Exception:
                pass
            self._save_job = None
        self._sv()
        self.closed = True
        for job in (self.tick_job, self.watch_job, self.start_job):
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except Exception:
                    pass
        self.tick_job = self.watch_job = self.start_job = None
        if self.wallpaper:
            self._kwl()
        _toff()
        try:
            self.root.destroy()
        except Exception:
            pass

    def rn(self):
        self.root.mainloop()

def mn(argv=None):
    p = argparse.ArgumentParser(
        description="An animated ASCII winter night for your desktop.")
    p.add_argument("--desktop", action="store_true",
                   help="borderless, pinned behind other windows")
    p.add_argument("--wallpaper", nargs="?", const="all", default=None, metavar="TARGET",
                   help="wallpaper behind the desktop icons: all (default), "
                        "primary, or e.g. 2 or 1,2")
    p.add_argument("--wallpaper-debug", action="store_true",
                   help="print WorkerW selection and attach details")
    p.add_argument("--wallpaper-span", action="store_true",
                   help="stretch one scene across all wallpaper monitors")
    p.add_argument("--preset", default=None,
                   help="starting look: a built-in preset or a saved look ("
                        + ", ".join(q["name"] for q in PRES) + ")")
    p.add_argument("--seed", type=int, default=None,
                   help="forest seed (same seed gives the same forest)")
    p.add_argument("--fps", type=int, default=None,
                   help="target frame rate (%d by default)" % DEFAULT_FPS)
    p.add_argument("--config", default=None, metavar="PATH",
                   help="settings file (default: per-user settings.json)")
    p.add_argument("--no-config", action="store_true",
                   help="ignore and do not write saved settings")
    p.add_argument("--install", action="store_true",
                   help="create desktop shortcuts (windowed, desktop, wallpaper) and exit")
    p.add_argument("--width", type=int, default=0,
                   help="window width (default: 78%% of the screen)")
    p.add_argument("--height", type=int, default=0,
                   help="window height (default: 78%% of the screen)")
    a = p.parse_args(argv)

    if a.install:
        cr, fa, er = mksc()
        for q in cr:
            print("Created", q)
        for q in er:
            print("Error:", q)
        for q in fa:
            print("Could not create", q)
        return 0 if cr and not fa and not er else 1

    if a.wallpaper and os.name != "nt":
        print("Wallpaper mode is Windows-only; running as a normal window.")
        a.wallpaper = None

    try:
        Ap(a).rn()
    except SystemExit:
        raise
    except Exception as e:
        import traceback
        lg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "winter_error.log")
        try:
            with open(lg, "w", encoding="utf-8") as f:
                traceback.print_exc(file=f)
        except OSError:
            pass
        try:
            from tkinter import messagebox
            messagebox.showerror(APP_NAME, "%s\n\nDetails were written to:\n%s" % (e, lg))
        except Exception:
            pass
        raise

if __name__ == "__main__":
    raise SystemExit(mn())