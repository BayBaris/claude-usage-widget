[Türkçe](README.md)

# Claude Usage Widget

![Python](https://img.shields.io/badge/Python-3-3776AB?style=for-the-badge&logo=python&logoColor=white) ![Language](https://img.shields.io/github/languages/top/BayBaris/claude-usage-widget?style=for-the-badge) ![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D4?style=for-the-badge) ![Stars](https://img.shields.io/github/stars/BayBaris/claude-usage-widget?style=for-the-badge) ![License](https://img.shields.io/github/license/BayBaris/claude-usage-widget?style=for-the-badge) ![Last commit](https://img.shields.io/github/last-commit/BayBaris/claude-usage-widget?style=for-the-badge)

A small always-on-top Windows window that shows your Claude Code plan limits and sessions without opening the Claude interface. The interface is available in Turkish and English: click the gauge icon to switch.

| Minimal | On hover | Compact |
| --- | --- | --- |
| ![Minimal view](Media/mini-en.png) | ![Unfolded alert tab](Media/mini-open-en.png) | ![Compact view](Media/compact-en.png)|

| Full: session | Full: weekly total | Full: monthly total |
| --- | --- | --- |
| ![1](Media/full-session-en.png) | ![2](Media/full-week-en.png) | ![3](Media/full-month-en.png) |

## 🍞 About

- 5-hour and weekly limit percentage, reset times and an estimate of when the limit fills up
- Three views: minimal, compact, full
- Alert tab in the minimal view: appears for a question, a permission request, a retry or a reached limit, and unfolds on hover; clicking a session row opens that session in the Claude app
- Session list: running (green), done (blue), waiting for an answer or permission (orange), retry (red)
- Tokens, cache hit rate, active time and changed lines; day, week, month and all time
- Opens upwards when near the bottom edge of the screen
- Show / hide with Ctrl+Alt+K or the tray icon

Everything is local: no credentials are read and no network requests are made.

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

## Known limitations

- A single command running longer than 10 minutes may show the session as done too early.
- If an approved command takes long, the dot stays orange until it finishes.
- A "retry" row stays until the session is written to again or archived.
- Tested on Windows only.

## 🍞 Technical Details

| Part | Role |
| --- | --- |
| `claude_kullanim.py` | Python + PySide6 window; reads session files under `~/.claude` |
| `usage-bridge/` | Claude Code mod (TypeScript); writes limits and permission waits to disk |
| `.claude-plugin/marketplace.json` | Makes the mod installable from GitHub |

Mod tests: `claude plugin test usage-bridge`

## License

[MIT](LICENSE). This project is not affiliated with Anthropic.

## 💃 Contact

[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/BayBaris) [![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/baybarisk) [![Instagram](https://img.shields.io/badge/Instagram-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/baybarisk/)

Barış Karakaya · Computer Engineer · Game Designer · Gamification
