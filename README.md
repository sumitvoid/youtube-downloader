<p align="center">
  <img src="assets/logo.svg" alt="YouTube" width="380">
</p>

<p align="center">
  <b>Terminal YouTube Downloader with Integrated Gofile File Sharing</b><br>
  Search YouTube, pick MP4 quality, download with live progress, and share via integrated Gofile — all inside one <code>youtube</code> command.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8%2B-blue?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/yt--dlp-powered-ff0000" alt="yt-dlp">
  <img src="https://img.shields.io/badge/ffmpeg-supported-00c853" alt="ffmpeg">
  <img src="https://img.shields.io/badge/Gofile-integrated-00b0ff" alt="Gofile Integrated">
</p>

---

## ⚡ Quick Install

**Linux / macOS**
```sh
curl -fsSL https://sumitvoid.github.io/youtube-downloader.sh | sh
```

**Windows (PowerShell)**
```powershell
wsl -e sh -c "curl -fsSL https://sumitvoid.github.io/youtube-downloader.sh | sh"
```

**Start Using**
```sh
youtube
```

---

## 🎬 Features & Commands

- **Paste Link or Search (`youtube`):**
  - Paste any YouTube URL (`youtube.com` or `youtu.be`), or type a search query to pick from the top 10 results.
- **MP4 Quality Selector:**
  - Lists available resolutions (`144p` up to `4K`) with real-time download progress, percentage, and ETA.
- **Integrated Gofile File Sharing:**
  - Automatically asks **Generate Gofile share link?** right after a video finishes downloading, followed by **Delete the video from workspace?** to save disk space.
  - Type `/share` at the main prompt, or run `youtube share` / `youtube share <file-or-folder>` from your terminal to upload any file directly via Gofile.
- **Safe `cookies.txt` Handling:**
  - Copies `cookies.txt` (from your current directory or install folder) to a temporary file per run so `yt-dlp` never overwrites your exported cookies.

| Command | Action |
| :--- | :--- |
| `youtube` | Launch interactive YouTube downloader (search, URL, or `/share`) |
| `youtube share` | Open interactive file browser and upload a file via integrated Gofile |
| `youtube share <path>` | Upload a specific file (or browse a folder) via integrated Gofile |

---

## 🍪 Fixing "Sign in to confirm you're not a bot"

YouTube may challenge cloud/datacenter IPs (such as GitHub Codespaces). To authenticate cleanly:

1. Open an **Incognito** browser window and sign in to YouTube.
2. Open `https://www.youtube.com/robots.txt` in that same tab.
3. Export cookies using a browser extension (e.g. **Get cookies.txt LOCALLY**).
4. Close the Incognito window immediately without browsing further.
5. Save the file as `cookies.txt` in your working folder or `youtube-downloader/cookies.txt`.

---

## 📁 Project Structure

```
Youtube-Downloader/
├── assets/
│   └── logo.svg       # Header logo
├── dl.py              # YouTube Downloader + integrated Gofile file sharing (youtube)
├── install.sh         # One-liner installer with YouTube banner & step progress
├── setup.sh           # Local repository installer wrapper
├── requirements.txt   # Python dependencies (yt-dlp, rich, questionary, requests, requests-toolbelt)
├── index.html         # System operations JSON status page
├── status.json        # Static JSON status endpoint
└── README.md
```
