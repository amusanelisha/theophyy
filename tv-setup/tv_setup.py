"""
Android TV "smooth & sleek" setup - one script, run from your laptop.

What it does (over your home Wi-Fi, using Google's official ADB tool):
  1. Downloads ADB automatically if you don't have it.
  2. Connects to your TV.
  3. Makes menus snappier (animation speed 0.5x).
  4. Clears app caches to free storage.
  5. Lets you pick apps to switch off (bloatware) - fully reversible.
  6. Opens FLauncher (free, open source) in the Play Store, waits for you to press
     Install, then sets it as your home screen.
  7. Copies 3 sleek dark wallpapers onto the TV.

Everything it changes is saved to tv_backup.json, so you can undo it with:
    python tv_setup.py --undo

Usage:
    python tv_setup.py                 (asks for the TV's IP address)
    python tv_setup.py 192.168.1.50    (IP given directly)
    python tv_setup.py --undo
"""

import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
BACKUP_FILE = os.path.join(HERE, "tv_backup.json")
WALLPAPER_DIR = os.path.join(HERE, "wallpapers")
TV_WALLPAPER_DIR = "/sdcard/Pictures/TV Wallpapers"

LAUNCHER_PKG = "me.efesser.flauncher"  # FLauncher: free, custom wallpapers allowed
ANIMATION_KEYS = [
    "window_animation_scale",
    "transition_animation_scale",
    "animator_duration_scale",
]
# Pre-installed apps that are safe to switch off if present (re-enable with --undo).
SAFE_SYSTEM_EXTRAS = {
    "com.google.android.play.games": "Google Play Games",
    "com.google.android.videos": "Google Play Movies & TV",
}

ADB = None
SERIAL = None


# ---------------------------------------------------------------- helpers

def say(msg=""):
    print(msg, flush=True)


def step(title):
    say()
    say("=" * 60)
    say("  " + title)
    say("=" * 60)


def ask_yes(question, default=True):
    hint = "[Y/n]" if default else "[y/N]"
    ans = input("%s %s " % (question, hint)).strip().lower()
    if not ans:
        return default
    return ans.startswith("y")


def run_adb(*args, check=False, timeout=60):
    cmd = [ADB] + (["-s", SERIAL] if SERIAL else []) + list(args)
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return ""
    out = (res.stdout or "") + (res.stderr or "")
    if check and res.returncode != 0:
        raise RuntimeError("adb %s failed:\n%s" % (" ".join(args), out))
    return out.strip()


def shell(cmd, timeout=60):
    return run_adb("shell", cmd, timeout=timeout)


# ---------------------------------------------------------------- ADB setup

def find_or_download_adb():
    global ADB
    exe = "adb.exe" if os.name == "nt" else "adb"
    local = os.path.join(HERE, "platform-tools", exe)
    for candidate in (local, shutil.which("adb")):
        if candidate and os.path.exists(candidate):
            ADB = candidate
            return

    system = platform.system().lower()
    name = {"windows": "windows", "darwin": "darwin"}.get(system, "linux")
    url = "https://dl.google.com/android/repository/platform-tools-latest-%s.zip" % name
    zip_path = os.path.join(HERE, "platform-tools.zip")
    say("Downloading ADB from Google (about 10 MB)...")
    try:
        urllib.request.urlretrieve(url, zip_path)
    except Exception as e:
        say("Could not download ADB (%s)." % e)
        say("Check your internet, or download 'SDK Platform-Tools' from")
        say("developer.android.com and unzip it next to this script.")
        sys.exit(1)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(HERE)
    os.remove(zip_path)
    if os.name != "nt":
        os.chmod(local, os.stat(local).st_mode | stat.S_IEXEC)
    ADB = local
    say("ADB ready.")


def connect(ip):
    global SERIAL
    SERIAL = ip if ":" in ip else ip + ":5555"
    say("Connecting to %s ..." % SERIAL)
    say(">> Look at your TV: if it asks 'Allow USB debugging?', tick")
    say("   'Always allow from this computer' and press OK.")
    for _ in range(30):
        subprocess.run([ADB, "connect", SERIAL], capture_output=True, text=True, timeout=15)
        state = subprocess.run([ADB, "-s", SERIAL, "get-state"],
                               capture_output=True, text=True).stdout.strip()
        if state == "device":
            say("Connected!")
            return
        time.sleep(3)
    say()
    say("Could not connect. Check that:")
    say("  - the TV and laptop are on the same Wi-Fi,")
    say("  - Developer options > USB debugging (or Network debugging) is ON,")
    say("  - the IP address is right (TV: Settings > Network > your Wi-Fi).")
    sys.exit(1)


# ---------------------------------------------------------------- backup

def load_backup():
    if os.path.exists(BACKUP_FILE):
        with open(BACKUP_FILE) as f:
            return json.load(f)
    return {"animations": {}, "disabled": []}


def save_backup(data):
    with open(BACKUP_FILE, "w") as f:
        json.dump(data, f, indent=2)


# ---------------------------------------------------------------- steps

def show_info():
    step("Your TV")
    model = shell("getprop ro.product.model")
    brand = shell("getprop ro.product.brand")
    version = shell("getprop ro.build.version.release")
    mem = shell("cat /proc/meminfo | head -1")
    disk = shell("df -h /data | tail -1")
    say("  Model:    %s %s" % (brand, model))
    say("  Android:  %s" % version)
    say("  Memory:   %s" % mem.replace("MemTotal:", "").strip())
    say("  Storage:  %s" % " ".join(disk.split()))


def speed_up_animations(backup):
    step("Snappier menus (animations 0.5x)")
    for key in ANIMATION_KEYS:
        if key not in backup["animations"]:
            old = shell("settings get global " + key)
            backup["animations"][key] = old if old and old != "null" else "1.0"
        shell("settings put global %s 0.5" % key)
    save_backup(backup)
    say("Done.")


def clear_caches():
    step("Clearing app caches")
    before = shell("df -h /data | tail -1")
    shell("pm trim-caches 999G", timeout=180)
    after = shell("df -h /data | tail -1")
    say("  Before: " + " ".join(before.split()))
    say("  After:  " + " ".join(after.split()))


def list_packages(flag=""):
    out = shell("pm list packages %s" % flag)
    return sorted(l.replace("package:", "").strip() for l in out.splitlines()
                  if l.startswith("package:"))


def disable_bloat(backup):
    step("Switch off apps you don't use")
    user_apps = [p for p in list_packages("-3 -e") if p != LAUNCHER_PKG]
    system_all = set(list_packages("-s -e"))
    extras = [p for p in SAFE_SYSTEM_EXTRAS if p in system_all]
    choices = user_apps + extras
    if not choices:
        say("Nothing to switch off.")
        return
    for i, pkg in enumerate(choices, 1):
        label = SAFE_SYSTEM_EXTRAS.get(pkg, "")
        say("  %2d. %s %s" % (i, pkg, ("(" + label + ")") if label else ""))
    say()
    say("Type the numbers to switch off, separated by spaces (e.g. 2 5 7).")
    say("Press Enter to skip. You can undo later with --undo.")
    picks = input("> ").split()
    for p in picks:
        if not p.isdigit() or not (1 <= int(p) <= len(choices)):
            continue
        pkg = choices[int(p) - 1]
        out = shell("pm disable-user --user 0 " + pkg)
        if "disabled" in out.lower():
            if pkg not in backup["disabled"]:
                backup["disabled"].append(pkg)
            say("  switched off: " + pkg)
        else:
            say("  could not switch off %s: %s" % (pkg, out))
    save_backup(backup)


def installed(pkg):
    return pkg in shell("pm list packages " + pkg)


def resolve(pkg, category):
    out = shell("cmd package resolve-activity --brief -a android.intent.action.MAIN "
                "-c %s %s" % (category, pkg))
    last = out.splitlines()[-1].strip() if out else ""
    return last if "/" in last else None


def install_launcher():
    step("Sleek home screen: FLauncher")
    if not installed(LAUNCHER_PKG):
        shell("am start -a android.intent.action.VIEW -d market://details?id=" + LAUNCHER_PKG)
        say(">> The Play Store is open on your TV. Press INSTALL with the remote.")
        say("   Waiting (up to 5 minutes)...")
        for _ in range(100):
            if installed(LAUNCHER_PKG):
                break
            time.sleep(3)
        else:
            say("Not installed yet - skipping. Run the script again after installing.")
            return
        time.sleep(5)  # let the install finish settling
    say("FLauncher is installed.")

    home = resolve(LAUNCHER_PKG, "android.intent.category.HOME")
    if home:
        out = shell("cmd package set-home-activity " + home)
        if "error" in out.lower() or "unknown" in out.lower():
            say("Could not set it as default automatically. Press Home on the")
            say("remote and choose FLauncher > Always. If Home still opens the")
            say("old screen: Settings > Apps > Show system apps > Android TV Home > Disable.")
        else:
            say("Set as your default home screen.")
    start = home or resolve(LAUNCHER_PKG, "android.intent.category.LEANBACK_LAUNCHER")
    if start:
        shell("am start -n " + start)


def push_wallpapers():
    step("Copying wallpapers to the TV")
    if not os.path.isdir(WALLPAPER_DIR):
        say("No wallpapers folder found - skipping.")
        return
    shell('mkdir -p "%s"' % TV_WALLPAPER_DIR)
    for name in sorted(os.listdir(WALLPAPER_DIR)):
        if not name.lower().endswith((".png", ".jpg", ".jpeg")):
            continue
        dest = "%s/%s" % (TV_WALLPAPER_DIR, name)
        run_adb("push", os.path.join(WALLPAPER_DIR, name), dest, timeout=120)
        shell('am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d "file://%s"' % dest)
        say("  " + name)
    say("Saved in: Pictures > TV Wallpapers")


def undo():
    step("Undoing changes")
    backup = load_backup()
    for key, val in backup.get("animations", {}).items():
        shell("settings put global %s %s" % (key, val))
        say("  restored %s = %s" % (key, val))
    for pkg in backup.get("disabled", []):
        shell("pm enable " + pkg)
        say("  switched back on: " + pkg)
    save_backup({"animations": {}, "disabled": []})
    say("All done. (FLauncher stays installed - uninstall it from Settings > Apps if you like.)")


# ---------------------------------------------------------------- main

def main():
    args = sys.argv[1:]
    undo_mode = "--undo" in args
    args = [a for a in args if a != "--undo"]

    say("Android TV smooth & sleek setup")
    find_or_download_adb()
    ip = args[0] if args else input("Enter your TV's IP address (e.g. 192.168.1.50): ").strip()
    connect(ip)

    if undo_mode:
        undo()
        return

    backup = load_backup()
    show_info()
    if ask_yes("\nMake menus snappier?"):
        speed_up_animations(backup)
    if ask_yes("Clear app caches to free storage?"):
        clear_caches()
    if ask_yes("Choose apps to switch off?"):
        disable_bloat(backup)
    if ask_yes("Install the sleek FLauncher home screen?"):
        install_launcher()
    if ask_yes("Copy the dark wallpapers to the TV?"):
        push_wallpapers()

    step("Finished!")
    say("Last few minutes on the TV, in FLauncher's settings (gear, top right):")
    say("  - Wallpaper > Custom > Pictures > TV Wallpapers > pick one")
    say("  - Applications > (i) > Hide for apps you don't use")
    say("  - Categories > Add Category (e.g. Watch, Music, Tools), then")
    say("    Applications > (+) to put each app in a section")
    say("Restart the TV once to apply everything.")
    say("To undo: python tv_setup.py --undo")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        say("\nStopped.")
