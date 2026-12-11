import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import questionary
import requests
from questionary import Style
from requests_toolbelt import MultipartEncoder, MultipartEncoderMonitor
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.progress import (
    Progress,
    BarColumn,
    TextColumn,
    TimeRemainingColumn,
    SpinnerColumn,
    DownloadColumn,
    TransferSpeedColumn,
)
from rich.text import Text

console = Console()
HERE = os.path.dirname(os.path.abspath(__file__))

PRIMARY_UPLOAD_URL = "https://upload.gofile.io/uploadfile"
SERVERS_API_URL = "https://api.gofile.io/servers"
GOFILE_BLUE = "#00b0ff"

style = Style([
    ("qmark", "fg:#ff0000 bold"),
    ("question", "bold"),
    ("pointer", "fg:#ff0000 bold"),
    ("highlighted", "fg:#ff4d4d bold"),
    ("selected", "fg:#00e676"),
    ("answer", "fg:#00e676 bold"),
    ("text", ""),
])

BANNER = [
    "██╗   ██╗ ██████╗ ██╗   ██╗████████╗██╗   ██╗██████╗ ███████╗",
    "╚██╗ ██╔╝██╔═══██╗██║   ██║╚══██╔══╝██║   ██║██╔══██╗██╔════╝",
    " ╚████╔╝ ██║   ██║██║   ██║   ██║   ██║   ██║██████╔╝█████╗  ",
    "  ╚██╔╝  ██║   ██║██║   ██║   ██║   ██║   ██║██╔══██╗██╔══╝  ",
    "   ██║   ╚██████╔╝╚██████╔╝   ██║   ╚██████╔╝██████╔╝███████╗",
    "   ╚═╝    ╚═════╝  ╚═════╝    ╚═╝    ╚═════╝ ╚═════╝ ╚══════╝",
]
BANNER_RED = "#ff0000"

LABELS = {
    4320: "8K UHD",
    2160: "4K Ultra HD",
    1440: "2K QHD",
    1080: "Full HD",
    720: "HD",
    480: "SD",
    360: "Low",
    240: "Very low",
    144: "Tiny",
}


def find_js_runtimes():
    """Return --js-runtimes args for installed JS runtimes needed by yt-dlp EJS."""
    args = []
    candidates = [
        ("deno", ["deno"]),
        ("node", ["node"]),
        ("quickjs", ["qjs", "quickjs"]),
        ("bun", ["bun"]),
    ]
    for runtime, bins in candidates:
        path = next((shutil.which(b) for b in bins if shutil.which(b)), None)
        if not path and runtime == "node":
            nvm_bins = sorted(
                glob.glob("/usr/local/share/nvm/versions/node/*/bin/node")
                + glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin/node")),
                reverse=True,
            )
            path = next((p for p in nvm_bins if os.access(p, os.X_OK)), None)
        if path:
            args += ["--js-runtimes", f"{runtime}:{path}"]
    return args


def find_cookies_file():
    """Checks current working directory first, then the script directory."""
    for candidate in (
        os.path.join(os.getcwd(), "cookies.txt"),
        os.path.join(HERE, "cookies.txt"),
    ):
        if os.path.isfile(candidate):
            return candidate
    return None


def build_cmd_with_temp_cookies(extra_args: list, use_cookies: bool = True) -> tuple[list, str]:
    """
    Builds a yt-dlp command and copies cookies.txt to a temporary file so yt-dlp
    never overwrites or strips the user's original cookies.txt on exit.
    """
    cmd = ["yt-dlp", "--no-check-certificate"] + find_js_runtimes()
    temp_cookie_path = None
    if use_cookies:
        src_cookies = find_cookies_file()
        if src_cookies:
            fd, temp_cookie_path = tempfile.mkstemp(prefix="yt_ck_", suffix=".txt")
            os.close(fd)
            shutil.copy2(src_cookies, temp_cookie_path)
            cmd += ["--cookies", temp_cookie_path]
    cmd += extra_args
    return cmd, temp_cookie_path


def cleanup_temp_cookie(temp_cookie_path: str):
    if temp_cookie_path and os.path.exists(temp_cookie_path):
        try:
            os.unlink(temp_cookie_path)
        except OSError:
            pass


def clear_terminal():
    """Completely clears visible terminal and scrollback buffer."""
    os.system("cls" if os.name == "nt" else "clear")
    sys.stdout.write("\033[3J\033[2J\033[H")
    sys.stdout.flush()


def banner():
    clear_terminal()
    t = Text(no_wrap=True)
    for i, line in enumerate(BANNER):
        t.append("  " + line + ("\n" if i < len(BANNER) - 1 else ""), style=f"bold {BANNER_RED}")
    console.print()
    console.print(t)
    console.print()


def show_error(msg):
    text = str(msg).strip()[-1200:] or "Unknown error occurred."
    if "no longer valid" in text or "rotated in the browser" in text:
        text += (
            "\n\nTip: Your cookies.txt cookies were rotated/expired by YouTube. "
            "Export a fresh cookies.txt from a new Incognito window (open youtube.com/robots.txt, "
            "export cookies, and close Incognito immediately without browsing further)."
        )
    elif "Sign in to confirm" in text or "not a bot" in text:
        text += (
            "\n\nTip: YouTube is blocking this cloud/Codespaces IP. Export fresh YouTube cookies "
            "(Incognito -> log in -> open youtube.com/robots.txt -> export to cookies.txt -> close Incognito) "
            "and place cookies.txt in this folder or your current directory."
        )
    console.print(Panel(text, title="Error", border_style="red"))


def run_json(args, status):
    for use_cookies in (True, False):
        cmd, temp_ck = build_cmd_with_temp_cookies(args, use_cookies=use_cookies)
        try:
            with console.status(f"[bold red]{status}", spinner="dots12"):
                r = subprocess.run(cmd, capture_output=True, text=True)
        finally:
            cleanup_temp_cookie(temp_ck)

        stdout = r.stdout.strip()
        if stdout:
            try:
                data = json.loads(stdout)
                if isinstance(data, dict):
                    return data
            except (json.JSONDecodeError, ValueError):
                pass

        err = r.stderr.strip() or r.stdout.strip() or "yt-dlp returned no output"
        if use_cookies and find_cookies_file() and ("no longer valid" in err or "Sign in to confirm" in err):
            continue
        show_error(err)
        return None
    return None


def dur(s):
    if not s:
        return "LIVE"
    h, rem = divmod(int(s), 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02}:{sec:02}" if h else f"{m}:{sec:02}"


def looks_like_url(text: str) -> bool:
    return text.startswith(("http://", "https://")) or bool(
        re.match(r"^(www\.|m\.|music\.)?(youtube\.com|youtu\.be)/", text, re.IGNORECASE)
    )


def human_size(n: int) -> str:
    for u in ["B", "KB", "MB", "GB", "TB"]:
        if n < 1024:
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"


def choose_file_to_share(start: str):
    """Arrow-key file browser for uploading any file to Gofile."""
    share_style = Style([
        ("qmark", f"fg:{GOFILE_BLUE} bold"),
        ("question", "bold"),
        ("pointer", f"fg:{GOFILE_BLUE} bold"),
        ("highlighted", f"fg:{GOFILE_BLUE} bold"),
        ("text", "fg:#9e9e9e"),
        ("answer", "fg:#00e676 bold"),
    ])
    cwd = os.path.abspath(start)
    while True:
        try:
            entries = sorted(os.scandir(cwd), key=lambda e: (not e.is_dir(), e.name.lower()))
        except PermissionError:
            cwd = os.path.dirname(cwd)
            continue
        entries = [e for e in entries if not e.name.startswith(".")]

        choices = []
        if os.path.dirname(cwd) != cwd:
            choices.append(questionary.Choice(".. (go up)", value="UP"))
        for e in entries:
            try:
                if e.is_dir():
                    choices.append(questionary.Choice(f"📁 {e.name}/", value="D:" + e.path))
                else:
                    choices.append(questionary.Choice(f"{e.name}   ({human_size(e.stat().st_size)})", value="F:" + e.path))
            except OSError:
                continue

        if not choices:
            console.print("[yellow]Empty folder.[/]")
            cwd = os.path.dirname(cwd)
            continue

        pick = questionary.select(
            f"Choose a file   {cwd}",
            choices=choices,
            qmark="📤",
            style=share_style,
            pointer=">",
            use_indicator=False,
            instruction=" ",
        ).ask()
        if pick is None:
            return None
        if pick == "UP":
            cwd = os.path.dirname(cwd)
        elif pick.startswith("D:"):
            cwd = pick[2:]
        else:
            return pick[2:]


def get_gofile_upload_urls() -> list:
    """Returns Gofile upload URLs: global endpoint plus dynamic server fallbacks."""
    urls = [PRIMARY_UPLOAD_URL]
    try:
        r = requests.get(SERVERS_API_URL, timeout=10)
        if r.status_code == 200:
            for srv in r.json().get("data", {}).get("servers", [])[:3]:
                name = srv.get("name")
                if name:
                    urls.append(f"https://{name}.gofile.io/contents/uploadfile")
                    urls.append(f"https://{name}.gofile.io/uploadfile")
    except Exception:
        pass
    return urls


def _upload_file_to_url(path: str, upload_url: str) -> dict:
    with Progress(
        SpinnerColumn(style=GOFILE_BLUE),
        TextColumn(f"[bold {GOFILE_BLUE}]Uploading"),
        BarColumn(bar_width=None, complete_style=GOFILE_BLUE, finished_style="green"),
        DownloadColumn(),
        TransferSpeedColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as prog:
        with open(path, "rb") as fh:
            enc = MultipartEncoder(
                fields={"file": (os.path.basename(path), fh, "application/octet-stream")}
            )
            task = prog.add_task("up", total=enc.len)
            mon = MultipartEncoderMonitor(enc, lambda m: prog.update(task, completed=m.bytes_read))
            r = requests.post(
                upload_url,
                data=mon,
                headers={"Content-Type": mon.content_type},
                timeout=None,
            )
            prog.update(task, completed=enc.len)
    r.raise_for_status()
    j = r.json()
    if j.get("status") != "ok":
        raise RuntimeError(j)
    return j["data"]


def gofile_upload(path: str) -> dict:
    last_err = None
    for url in get_gofile_upload_urls():
        try:
            return _upload_file_to_url(path, url)
        except Exception as e:
            last_err = e
    raise RuntimeError(last_err or "All Gofile upload endpoints failed.")


def print_share_panel(link: str):
    console.print(
        Panel(
            Text.assemble(
                ("✔ Uploaded!\n\n", "bold green"),
                (link, f"bold underline {GOFILE_BLUE}"),
            ),
            title="Share this link",
            border_style="green",
        )
    )


def run_share_flow(target_arg: str = None):
    """Interactive Gofile file share merged directly into youtube."""
    if target_arg:
        arg_path = os.path.abspath(target_arg)
        if os.path.isfile(arg_path):
            path = arg_path
        elif os.path.isdir(arg_path):
            path = choose_file_to_share(arg_path)
        else:
            show_error(f"Path not found: {target_arg}")
            return
    else:
        path = choose_file_to_share(os.getcwd())

    if not path:
        return

    fname = os.path.basename(path).lower()
    if fname == "cookies.txt" or "cookie" in fname or fname == ".env":
        console.print(f"[bold red]⚠ {escape(os.path.basename(path))} may contain sensitive credentials![/]")
        if not questionary.confirm("Really upload it?", default=False, style=style, auto_enter=False).ask():
            return

    try:
        data = gofile_upload(path)
    except Exception as e:
        show_error(f"Gofile upload failed: {e}")
        return

    print_share_panel(data.get("downloadPage") or "no link returned")
    if questionary.confirm("Delete the file from workspace?", default=False, qmark="🗑 ", style=style, auto_enter=False).ask():
        try:
            os.remove(path)
            console.print(f"[bold green]✔ Deleted from workspace:[/] [white]{escape(os.path.basename(path))}[/]")
        except OSError as e:
            show_error(f"Could not delete file: {e}")


def pick_video():
    q = questionary.text("Paste a link, type a search, or /share:", qmark="🔎", style=style).ask()
    if not q or not q.strip():
        return None
    q = q.strip()
    if q.lower() in ("/share", "share"):
        return "SHARE"
    if looks_like_url(q):
        if not q.startswith(("http://", "https://")):
            q = "https://" + q
        return q
    res = run_json(["--flat-playlist", "-J", f"ytsearch10:{q}"], f'Searching for "{q}"...')
    if not res:
        return "RETRY"
    entries = [e for e in res.get("entries", []) if e and e.get("id")]
    if not entries:
        show_error("No results found.")
        return "RETRY"
    choices = [
        questionary.Choice(
            f"{(e.get('title') or 'Untitled')[:60]:<60}  {(e.get('channel') or '')[:20]:<20}  {dur(e.get('duration'))}",
            value=f"https://www.youtube.com/watch?v={e['id']}",
        )
        for e in entries
    ]
    return questionary.select(
        "Pick a video (↑/↓, Enter):",
        choices=choices,
        qmark="🎬",
        style=style,
        pointer="▶",
    ).ask()


def pick_quality(info):
    if not info:
        show_error("yt-dlp returned no info. Try updating: pip install -U yt-dlp")
        return None
    video_fmts = [
        f for f in info.get("formats", [])
        if f.get("height") and f.get("vcodec") not in (None, "none", "")
    ]
    heights = sorted({f["height"] for f in video_fmts}, reverse=True)

    console.print(
        Panel(
            f"[bold]{escape(info.get('title', 'Unknown'))}[/]\n"
            f"[dim]{escape(info.get('channel') or info.get('uploader') or '')}  •  {dur(info.get('duration'))}[/]",
            border_style="red",
            title="Selected video",
        )
    )
    if not heights:
        choices = [questionary.Choice("Best available (auto MP4)", value=0)]
    else:
        choices = [questionary.Choice(f"{h}p  {LABELS.get(h, '')}".rstrip(), value=h) for h in heights]

    return questionary.select(
        "Choose quality:",
        qmark="🎞 ",
        style=style,
        pointer="▶",
        choices=choices,
    ).ask()


def download(url, h):
    if not shutil.which("ffmpeg"):
        console.print("[yellow]⚠ ffmpeg not found in PATH; merged MP4 quality may be limited.[/]")

    if h and h > 0:
        fmt = (
            f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/"
            f"bv*[height<={h}][ext=mp4]+ba/"
            f"bv*[height<={h}]+ba/"
            f"b[height<={h}]/"
            f"bestvideo[height<={h}]+bestaudio/best[height<={h}]"
        )
    else:
        fmt = "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b/best"

    dl_args = [
        "--no-playlist",
        "-q",
        "--progress",
        "--newline",
        "--no-simulate",
        "--progress-template",
        "download:PROG:%(info.vcodec|none)s:%(info.acodec|none)s:%(progress._percent_str)s",
        "--print",
        "after_move:PATH:%(filepath)s",
        "-f",
        fmt,
        "--merge-output-format",
        "mp4",
        url,
    ]

    cmd, temp_ck = build_cmd_with_temp_cookies(dl_args, use_cookies=True)
    path = ""
    logs = []
    try:
        with Progress(
            SpinnerColumn(style="red"),
            TextColumn("[bold red]{task.description}"),
            BarColumn(bar_width=None, complete_style="red", finished_style="green"),
            TextColumn("[bold]{task.percentage:>5.1f}%"),
            TimeRemainingColumn(),
            console=console,
        ) as prog:
            task = prog.add_task("Downloading", total=100)
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for raw_line in p.stdout:
                line = raw_line.strip()
                if line.startswith("PATH:"):
                    path = line[5:].strip()
                    continue
                if line.startswith("PROG:"):
                    m = re.match(r"PROG:([^:]*):([^:]*):\s*([\d.]+)%", line)
                    if m:
                        vcodec, acodec, pct = m.group(1), m.group(2), float(m.group(3))
                        if vcodec != "none" and acodec == "none":
                            desc = "Downloading video"
                        elif acodec != "none" and vcodec == "none":
                            desc = "Downloading audio"
                        else:
                            desc = "Downloading"
                        prog.update(task, description=desc, completed=pct)
                elif line:
                    logs.append(line)
            p.wait()
            if p.returncode == 0:
                prog.update(task, description="Completed", completed=100)
    finally:
        cleanup_temp_cookie(temp_ck)

    if p.returncode != 0:
        show_error("\n".join(logs[-20:]) or "Download failed.")
        return None
    if not path or not os.path.exists(path):
        show_error("\n".join(logs[-20:]) or "Download completed, but output file was not found.")
        return None

    size = os.path.getsize(path) / 1024 / 1024
    console.print(
        Panel(
            f"[bold green]✔ Done![/]\n[white]{escape(os.path.basename(path))}[/]\n"
            f"[dim]{size:.1f} MB  •  {escape(os.path.dirname(os.path.abspath(path)))}[/]",
            border_style="green",
        )
    )
    return path


def handle_post_download(path: str):
    """Prompts to share the downloaded video via Gofile and optionally delete it."""
    if not path or not os.path.exists(path):
        return

    if questionary.confirm("Generate Gofile share link?", default=True, qmark="📤", style=style, auto_enter=False).ask():
        try:
            data = gofile_upload(path)
            print_share_panel(data.get("downloadPage") or "no link returned")
        except Exception as e:
            show_error(f"Gofile upload failed: {e}")
            return

        if questionary.confirm("Delete the video from workspace?", default=False, qmark="🗑 ", style=style, auto_enter=False).ask():
            try:
                os.remove(path)
                console.print(f"[bold green]✔ Deleted from workspace:[/] [white]{escape(os.path.basename(path))}[/]")
            except OSError as e:
                show_error(f"Could not delete file: {e}")


def main():
    if len(sys.argv) > 1 and sys.argv[1].lower() in ("share", "/share", "--share"):
        banner()
        target = sys.argv[2] if len(sys.argv) > 2 else None
        run_share_flow(target)
        console.print("[bold red]Bye! 👋[/]")
        return

    while True:
        banner()
        url = pick_video()
        if not url:
            break
        if url == "SHARE":
            run_share_flow()
            break
        if url == "RETRY":
            if not questionary.confirm("Try another search/link?", default=True, qmark="🔁", style=style).ask():
                break
            continue
        info = run_json(["--no-playlist", "-J", url], "Fetching available qualities...")
        if not info:
            if not questionary.confirm("Try another video?", default=True, qmark="🔁", style=style).ask():
                break
            continue
        h = pick_quality(info)
        if h is None:
            break
        path = download(url, h)
        if path:
            handle_post_download(path)
            break
        if not questionary.confirm("Try another video?", default=True, qmark="🔁", style=style).ask():
            break
    console.print("[bold red]Bye! 👋[/]")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[bold red]Cancelled.[/]")
