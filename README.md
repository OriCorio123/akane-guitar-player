# Akane Guitar Player | Neverness to Everness

Play your favorite songs automatically inside Neverness to Everness! Load any song or sheet music file.

---

## Watch It in Action

[![Watch the Akane Guitar Player Demo](https://img.youtube.com/vi/YU4XvFUa6bg/maxresdefault.jpg)](https://youtu.be/YU4XvFUa6bg?si=9so3dP7N4lDgVjlk)

▶ **[Click here to watch demo](https://youtu.be/YU4XvFUa6bg?si=9so3dP7N4lDgVjlk)**

---

## How to Use It (Windows)

1. **Download and extract** the release `.zip` from the **Releases** page.
   - Make sure to extract the **entire `AkaneGuitarPlayer` folder** together. Do not move `GamePianoPlayer.exe` out by itself.
2. Double-click **`Akane Guitar Player.exe`** to open the app.
   - Click **Yes** when Windows asks for admin permission. This is required so Windows lets the app press keys inside your game.
3. Click **Load File** \.
4. Pick a track from **Tracks** (or click **Add to Queue** to build a playlist).
5. Adjust **Transpose**, **BPM**, **Countdown**, or **Melody only** if you want.
6. Open your game's instrument screen, then press **`F8`** (or click **Play**).

---

## Keyboard Shortcuts



| Action | Shortcut |
| --- | --- |
| ▶Play / ⏸Pause | `F8` |
| ⏹Stop | `F9` |
| 🔁Restart song | `F10` |
| ⏭Next / ⏮Previous song in queue | `Ctrl + Alt + Right` / `Ctrl + Alt + Left` |
| ⬆Speed Up / ⬇Down (±5 BPM) | `Ctrl + Alt + Up` / `Ctrl + Alt + Down` |
| Pitch Up / Down (±1 semitone) | `Ctrl + Alt + PageUp` / `Ctrl + Alt + PageDown` |
| 🎵Melody Only On / Off | `Ctrl + Alt + M` |
| Show / Hide Mini Window | `Ctrl + Alt + O` |

> **Tip:** NTE uses `F8` for entering camera,but you can use it while Akane is in guitar mode because it doesn't open camera.

---

## What You Can Do With It

- **Play Almost Any Music File:**
  - **Sheet Music Files:** MusicXML (`.mxl`, `.musicxml`, `.xml`)
  - **MIDI Songs:** `.mid`, `.midi`
  - **Guitar Pro Tabs:** `.gp3`, `.gp4`, `.gp5`
  - **PDF & Image Sheet Music:** `.pdf`, `.png`, `.jpg`, `.jpeg` (reads the notes from the page automatically)
  - **Audio Files:** `.mp3`, `.wav`, `.flac`, `.ogg`, `.m4a` *(experimental — works best on solo melodies)*
- **Pick Which Part to Play:**
  - Two-hand songs are automatically split so you can play the **full song**, just the **melody**, or just the **chords**.
- **Build a Song Queue:**
  - Add multiple songs to your queue, move songs **Up** or **Down**, remove tracks, and skip between songs while in-game.
- **Adjust Everything Live:**
  - Change the **BPM (speed)** and **Transpose (pitch)** even while a song is already playing.
  - Click **Auto-fit Transpose** to automatically shift a song into the best pitch range for the in-game instrument.
  - Turn on **Melody only** to play just the main tune instead of heavy chords.
  - Set a **Countdown** (0–10 seconds) so you have time to switch back to your game before the first note plays.
- **See Notes & Control From Inside Your Game:**
  - Watch the live **Key Preview** light up as each note is played.
  - Toggle the always-on-top **Mini Window** (`Ctrl+Alt+O`) to keep an eye on the current song, speed, and pitch over borderless-windowed games.
  - Optional short **audio beeps** confirm when a keyboard shortcut works while playing fullscreen.
- **Save Your Tweaks:**
  - Use **Export MIDI** or **Export MusicXML** to save a cleaned-up or edited version of a song.

---





## In-Game Keyboard Layout

The app is pre-configured for the 3-row, 36-note instrument (`E3` to `D#6`):

| Row | Notes | Keys |
| --- | --- | --- |
| **TRE** (High) | E5 – D#6 | `1` `2` `3` `4` `5` `6` `7` `8` `9` `0` `-` `=` |
| **MID** (Middle) | E4 – D#5 | `q` `w` `e` `r` `t` `y` `u` `i` `o` `p` `[` `]` |
| **BAS** (Low) | E3 – D#4 | `a` `s` `d` `f` `g` `h` `j` `k` `l` `;` `'` `Enter` |

Notes higher or lower than this range are automatically shifted into range by octaves.

---

## Quick Troubleshooting

- **Nothing happens in my game:** Make sure you clicked **Yes** on the Windows permission prompt when opening `Akane Guitar Player.exe`. If your game runs as Administrator, the app must run as Administrator too.
- **The song sounds too high, too low, or cluttered:** Click **Auto-fit Transpose**, or turn on **Melody only**.
- **A PDF or sheet image has wrong notes:** Clean, high-resolution sheet music images work best. You can also click **Export MusicXML**, fix any wrong notes in a free editor like MuseScore, and reload it.


