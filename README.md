# Chef Vision v0.1

Chef Vision is a Windows desktop app that uses your webcam as the eyes of an AI chef assistant.
Point a camera at your station and press a button. Chef Vision takes **one photo**, sends it to
an AI vision model, then shows the answer on screen and reads it aloud.

```
Webcam → Chef Vision app → AI vision model → chef-focused answer → screen + spoken answer
```

---

## 1. First-time setup (about 10 minutes)

### Step 1: Install Python (one time only)

1. Go to **https://www.python.org/downloads/** and click the yellow **Download Python 3.12** (or newer) button.
2. Run the downloaded installer.
3. **Important:** on the first screen, tick **"Add python.exe to PATH"**, then click **Install Now**.
4. When it finishes, click **Close**.

### Step 2: Get the Chef Vision files

1. On the GitHub page for this project, click the green **Code** button, then **Download ZIP**.
2. Right-click the downloaded ZIP and choose **Extract All...**. Put it somewhere easy to find, such as `Documents\ChefVision`.

### Step 3: Install Chef Vision

1. Open the extracted folder.
2. Double-click **`install.bat`**.
   - If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**.
3. Wait for it to finish (1 to 3 minutes). Notepad then opens a file called `.env`.

### Step 4: Add your API key

Chef Vision uses Claude, Anthropic's AI, to look at the photos. You need an API key:

1. Go to **https://console.anthropic.com**, sign up or log in, and add some credit under **Billing**.
2. Go to **API Keys**, click **Create Key**, and copy the key. It starts with `sk-ant-`.
3. In the Notepad window from Step 3, find this line:
   ```
   ANTHROPIC_API_KEY=
   ```
   and paste your key straight after the `=` with no spaces:
   ```
   ANTHROPIC_API_KEY=sk-ant-api03-xxxxxxxx...
   ```
4. Click **File → Save**, then close Notepad.

> To edit the key later, open the Chef Vision folder, right-click the file named `.env`
> and choose **Open with → Notepad**. Keep this file private and don't share it.

**No key yet?** You can still try the app. In `.env`, change `CHEF_VISION_PROVIDER=anthropic`
to `CHEF_VISION_PROVIDER=mock`. The camera and buttons work normally and you get a demo reply
instead of a real AI answer.

---

## 2. Starting Chef Vision

Double-click **`start_chef_vision.bat`**.

A black window opens briefly (leave it open; it closes when you close Chef Vision), then the
Chef Vision window appears full-screen.

Tip: right-click `start_chef_vision.bat` → **Send to → Desktop (create shortcut)** to get a desktop icon.

---

## 3. Using Chef Vision

### Choosing your webcam

- Chef Vision picks the first camera it finds when it starts.
- To use a different camera, click the **camera box** at the top of the **LIVE CAMERA** panel and pick one from the list.
- Just plugged a camera in? Press **⟳ Refresh cameras**.
- OBS Virtual Camera shows up in the list like any other webcam (start the virtual camera in OBS first, then press **Refresh cameras**).
- A badge in the corner of the video shows **● LIVE**, and the line under the preview shows the camera state:
  **● Live** (green) or **● Camera disconnected** (red).
  If a camera is unplugged, Chef Vision keeps retrying and picks it up again automatically when it comes back.

### Asking questions

- **Quick action buttons**: press one and Chef Vision asks straight away:
  WHAT DO YOU SEE? · CHECK MY STATION · COUNT PORTIONS · IDENTIFY INGREDIENTS · WHAT SHOULD I DO NEXT?
- **Your own question**: type into the **ASK CHEF VISION** box (for example "Is anything obviously missing from this workstation?")
  and press **Enter** or the big orange **ASK CHEF VISION** button.
- While a photo is being analysed, the top-right badge blinks **ANALYSING IMAGE** in amber, the video gets an
  amber border with a **FRAME SENT · ANALYSING** badge, and a progress bar runs above the answer.
  Answers usually take a few seconds.
- The answer appears under **CHEF VISION RESPONSE** and is read aloud.
  Switch off **Read answers aloud** to turn the voice off. Press **■ Stop speaking** (or the **Esc** key) to cut it short.

### What Chef Vision will and won't do

Chef Vision only describes what it can see in that one photo. It separates what it can see from
what it's guessing, says when the picture is too dark or blurry, and **won't** tell you food is safe,
cooked through or at temperature from how it looks. Always use a probe thermometer and your HACCP procedures.

### Privacy

- The live preview never leaves your computer.
- A single photo is sent to the AI **only** when you press a button or hit Enter. Nothing is uploaded continuously.
- The amber **ANALYSING IMAGE** badge is shown whenever a photo is being analysed.
- Each question costs a small amount of API credit, roughly a cent or two with the default settings.

---

## 4. Troubleshooting

| Problem | What to do |
|---|---|
| `install.bat` says **Python was not found** | Reinstall Python (Step 1) and make sure **Add python.exe to PATH** is ticked. Restart the computer, then run `install.bat` again. |
| "Windows protected your PC" | Click **More info**, then **Run anyway**. |
| **"No AI key set up yet"** message | The key is missing from `.env`. See Step 4. Make sure the file is called `.env`, not `.env.txt`: in File Explorer, click **View → Show → File name extensions** to check. |
| **"The Anthropic API key was rejected"** | The key was mistyped or deleted. Create a new key and paste it again, with no spaces or quote marks. |
| **"doesn't have access to this model"** or billing errors | Add credit to your Anthropic account under **Billing**. |
| **"Couldn't reach the AI service"** | Check the internet connection. Kitchen Wi-Fi drops are common, so just try again. |
| **No cameras found** | Plug the webcam in, close other apps that use it (Teams, Zoom, Camera, OBS preview), then press **Refresh cameras**. |
| Camera shows but the picture is black | Another app may be holding the camera, or the lens cover/privacy shutter is closed. Also check **Windows Settings → Privacy & security → Camera** and turn on **Let desktop apps access your camera**. |
| Camera says **disconnected** | Check the USB cable. Chef Vision reconnects by itself when the camera comes back. Try a different USB port if it keeps dropping. |
| No voice | Check the volume and that the **Read answers aloud** switch is on. Voices are set in **Windows Settings → Time & language → Speech**. |
| Answers are slow | Normal answers take about 3 to 10 seconds. `CHEF_VISION_EFFORT=low` in `.env` is the fastest setting. |
| Anything else | Open `logs\chef_vision.log` in the Chef Vision folder. The last lines usually explain the problem. |

To reinstall from scratch, delete the `.venv` folder and run `install.bat` again. Your `.env` settings are kept.

---

## 5. Settings (`.env` file)

| Setting | Default | Meaning |
|---|---|---|
| `CHEF_VISION_PROVIDER` | `anthropic` | `anthropic` for real AI answers, `mock` for offline demo mode |
| `ANTHROPIC_API_KEY` | *(empty)* | Your Anthropic API key |
| `CHEF_VISION_MODEL` | `claude-opus-5` | Which Claude model analyses the photos |
| `CHEF_VISION_EFFORT` | `low` | `low` is fastest; `medium` or `high` think harder but are slower |
| `CHEF_VISION_SPEAK` | `true` | Read answers aloud when the app starts |
| `CHEF_VISION_SPEECH_RATE` | `1` | Voice speed from `-10` (slow) to `10` (fast) |
| `CHEF_VISION_MAX_CAMERAS` | `6` | How many camera slots to scan (only used when camera names can't be read) |

Restart Chef Vision after changing settings.

---

## 6. For developers

### Project layout

```
chef_vision/
  main.py                  start-up: wires cameras, AI provider, speech and UI together
  config.py                settings from environment variables / .env
  camera/
    base.py                CameraSource + CameraProvider interfaces, CameraInfo
    webcam.py              USB, built-in and virtual webcams (OpenCV + DirectShow names)
    registry.py            combines all camera providers into one list
    manager.py             background capture thread, disconnect detection, auto-reconnect
  vision/
    base.py                VisionProvider interface (image + question -> answer)
    anthropic_provider.py  Claude implementation
    mock_provider.py       offline demo provider
    factory.py             picks the provider named in CHEF_VISION_PROVIDER
    images.py              frame -> resized JPEG
  assistant/
    prompts.py             Chef Vision system prompt + quick actions
    chef_assistant.py      frame + question -> provider -> ChefAnswer
  speech/tts.py            Windows speech (PowerShell System.Speech), stoppable
  ui/app.py, ui/theme.py   CustomTkinter window, dark kitchen theme
tests/                     automated tests (fake cameras and fake AI, no key needed)
```

### Run from a terminal

```
.venv\Scripts\python -m chef_vision
.venv\Scripts\python -m pytest
```

### Extension points for future versions

| Future feature | Where it plugs in |
|---|---|
| Other AI providers (other vendors, local models) | New class implementing `VisionProvider` in `vision/`, registered in `vision/factory.py` |
| OBS Virtual Camera | Already works as a webcam. A dedicated OBS/NDI/RTSP stream would be a new `CameraProvider` |
| Meta Ray-Ban camera input | New `CameraProvider` + `CameraSource` in `camera/`, registered in `main.py` |
| Multiple simultaneous cameras | One `CameraManager` per camera; the manager is already self-contained |
| Continuous visual monitoring | A scheduler calling `ChefAssistant.ask` with `CameraManager.latest_frame()`. It must keep the analysing indicator and should be opt-in |
| Microphone input / "Chef Vision" wake phrase | New speech-input module next to `speech/tts.py` that calls `ChefVisionApp.ask(question)` |
| Timers, recipes, prep lists, HACCP, waste logging, student training, technique assessment | New modes in `assistant/` (own prompts and quick actions), plus UI panels |
| Kitchen Memory / Base44 integration | Store `ChefAnswer` records from `assistant/`; sync them from a separate integration module |
