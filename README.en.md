[Türkçe](README.md)

# Claude Usage Widget

![Python](https://img.shields.io/badge/Python-3-3776AB?style=for-the-badge&logo=python&logoColor=white) ![Language](https://img.shields.io/github/languages/top/BayBaris/claude-usage-widget?style=for-the-badge) ![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D4?style=for-the-badge) ![Stars](https://img.shields.io/github/stars/BayBaris/claude-usage-widget?style=for-the-badge) ![License](https://img.shields.io/github/license/BayBaris/claude-usage-widget?style=for-the-badge) ![Last commit](https://img.shields.io/github/last-commit/BayBaris/claude-usage-widget?style=for-the-badge)

[![Release](https://img.shields.io/github/v/release/BayBaris/claude-usage-widget?style=for-the-badge&label=Download)](https://github.com/BayBaris/claude-usage-widget/releases/latest)

A small always-on-top Windows window that shows your Claude Code limits and sessions. For anyone tired of opening the settings page to ask "how much do I have left?".

## 🍞 About

You hand Claude a long task and switch windows. Twenty minutes later you come back, and Claude has been asking you a question for nineteen of them. This window exists to shorten that wait.

- 5-hour and weekly limits, reset times, and a "when does it fill up at this pace" estimate for the 5-hour limit
- Recent sessions: running (green), done (blue), waiting for an answer or permission (orange), retry (red)
- When something is waiting, a tab slides out below the bar; click its row to open that session in the Claude app
- Per session: tokens, cache hit rate, active time and changed lines; totals by day, week, month and all time
- Turkish and English interface

## Screenshots

| Minimal | On hover | Compact |
| --- | --- | --- |
| ![Minimal view](Media/mini-en.png) | ![Unfolded alert tab](Media/mini-open-en.png) | ![Compact view](Media/compact-en.png) |

| Full: session | Full: weekly total | Full: monthly total |
| --- | --- | --- |
| ![Session view](Media/full-session-en.png) | ![Weekly total](Media/full-week-en.png) | ![Monthly total](Media/full-month-en.png) |

## So what is different about this one?

Three things set this window apart for me.

- **It never touches your credentials.** It does not read Claude's sign-in key and makes no network requests. All data comes from files on your computer.
- **Limits and sessions in one place.** How much of the limit is left, which session is running and which one is waiting for you, all in the same window.
- **One click to the one that is waiting.** A session that needs an answer or permission shows up in the tab; clicking it opens that session in the Claude app.

There is a cost: since it does not read the key, limit data refreshes only when Claude Code runs and sends it. When you sleep, it sleeps too.

## Installation

Requirements: Windows, [Python 3](https://www.python.org/downloads/) and a recent Claude Code (tested with 2.1.348).

### 1. The window

1. Download `Source code (zip)` from [Releases](https://github.com/BayBaris/claude-usage-widget/releases) and extract it to a permanent folder.
2. Double-click `kur.bat`.

The script installs PySide6, adds a desktop shortcut and opens the window. It adds a `statusLine` to your Claude Code settings only if there is none (the old file is kept as `settings.json.yedek`). Run it again if you move the folder.

### 2. The mod (usage-bridge)

Needed for live limits in the desktop app and for showing sessions that wait for permission. In a terminal:

```powershell
claude plugin marketplace add BayBaris/claude-usage-widget
```

```powershell
claude plugin install usage-bridge@claude-usage-widget
```

Then restart the Claude app.

### Start with Windows

Press `Win+R`, type `shell:startup` and copy the "Claude Kullanim" desktop shortcut into that folder.

### Uninstall

Run `claude plugin uninstall usage-bridge@claude-usage-widget`, delete the shortcuts and remove the `statusLine` entry from `~/.claude/settings.json`.

## Usage

| What | How |
| --- | --- |
| Show / hide | Ctrl+Alt+K or the tray icon |
| Move | Drag it by any empty spot |
| Switch language | The gauge icon at the top left |
| See what is waiting | Hover over the tab in the minimal view |
| Back to your latest session | The heart icon |

## Known limitations

- A single command running longer than 10 minutes may show the session as done too early. An impatient window.
- If an approved command takes long, the dot stays orange until it finishes.
- A "retry" row stays until the session is written to again or archived.
- Opening a session uses a link address of the app that is not documented; an update may break it.
- Tested on Windows only.

## 🍞 Technical Details

- A single-file window written in Python and PySide6
- Data is read from the session files under `~/.claude`
- `usage-bridge` is a small Claude Code mod (TypeScript) that writes limits and permission waits to disk
- Animations are drawn at the screen's refresh rate; the live interface is not re-laid-out every frame, so text does not jitter
- Mod tests: `claude plugin test usage-bridge`

## License

[MIT](LICENSE). This project is not affiliated with Anthropic.

## 💃 Contact

[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/BayBaris) [![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/baybarisk) [![Instagram](https://img.shields.io/badge/Instagram-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/baybarisk/)

Barış Karakaya · Computer Engineer · Game Designer · Gamification
