# Stage Tour Keybind Studio

Play **Stage Tour** with custom keyboard keys while keeping your game files untouched. This tool only remaps your keys when **Stage Tour** is the active window.

## What You Need

1. **Windows** (10 or 11)
2. **Python 3.10+**
3. **`keyboard` library** — Open PowerShell and run:

```powershell
pip install keyboard
```

## Step-by-Step Setup (So It Works Every Time)

### 1. Open PowerShell as Administrator
Right-click **PowerShell** and choose **Run as administrator**. Running as Admin helps the remapper capture keys and detect the game window reliably.

### 2. Start the App
Go to your project folder in PowerShell and run:

```powershell
python stage_tour_binds_v0.5.4.py
```

### 3. Link Stage Tour
* Click **Browse .EXE** and pick your **Stage Tour** `.exe` file, **or** open the game first and click **Pick Window** (then click inside the game window within 3 seconds).
* Want to launch the game from the app? Click **Launch Game** once your `.exe` is linked.

### 4. Set Your Keys
* **Left button (`YOUR KEY`):** Click it and press the key you want to use (press `Esc` to cancel).
* **Right button (`GAME KEY`):** Shows what **Stage Tour** expects (`1–5` for lanes, `RETURN` for Strum, `BACKSPACE` for Star Power). Only change this if your in-game keys are different.
* **Tip:** Don't use the same `YOUR KEY` for two different actions.

### 5. Connect and Play
Click **Connect Game** and switch into **Stage Tour**. Watch the status dot:
* **Green:** Working in **Stage Tour**.
* **Amber:** Game is in the background—your keyboard works normally everywhere else.
* **Red:** Game window wasn't found yet.

Press **`F12`** or click **Disconnect** anytime to turn remapping off.

## Quick Fixes If Something Isn't Working

* **Keys don't work in-game:** Make sure PowerShell is running as **Administrator**, you clicked **Connect Game**, and the status dot is **Green**.
* **Star Power or Strum doesn't trigger:** Check that your **GAME KEY** matches what **Stage Tour** uses, your `YOUR KEY` isn't used twice, and your Star Power meter is charged.
* **Remapped keys type in other apps:** Check **LINKED TARGET** to make sure it's pointing to **Stage Tour**, and confirm the status turns **Amber** when you click outside the game.
* **Wrong default keys showing:** Click **Reset Defaults (1–5)** at the bottom-left.
* **App crashes:** Check `crash.log` in the same folder for error details.

## Files Created Automatically

* `binds.json` — Saves your linked game and custom keybinds.
* `crash.log` — Saves error messages if something crashes.

*(Both are ignored by `.gitignore` so your personal paths and logs stay off GitHub.)*