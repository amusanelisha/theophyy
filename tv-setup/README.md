# Android TV: smooth & sleek setup (one script)

Runs from your laptop over Wi-Fi and sets up your TV in one go:
faster menus, freed storage, bloatware switched off, a clean
Projectivy home screen and dark wallpapers. Everything can be undone.

## One-time on the TV (2 minutes)
1. **Settings > Device Preferences > About** (or Settings > System > About)
   and click **Build** 7 times until it says "You are a developer".
2. Go back and open **Developer options**. Turn **USB debugging** ON
   (and **Network debugging** if your TV has it).
3. Note the TV's **IP address**: Settings > Network > your Wi-Fi network.

## On your laptop (same Wi-Fi as the TV)
You need Python installed (python.org; on Windows tick "Add to PATH").

- **Windows:** double-click `Run on Windows.bat`
- **Mac / Linux:** `python3 tv_setup.py`

Type the TV's IP address, accept the "Allow debugging?" prompt on the TV,
then answer Y/N to each step. The only thing you press on the TV is
**Install** in the Play Store for Projectivy.

## Undo
`python tv_setup.py --undo` restores animation speeds and switches every
app back on.
