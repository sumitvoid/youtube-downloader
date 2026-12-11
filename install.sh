#!/bin/sh
set -e

BASE_URL="${YT_INSTALL_BASE_URL:-https://sumitvoid.github.io/youtube-downloader}"
if [ -n "${YT_INSTALL_DIR:-}" ]; then
    INSTALL_DIR="$YT_INSTALL_DIR"
elif [ "$(basename "$(pwd)")" = "youtube-downloader" ] || [ "$(basename "$(pwd)")" = "Youtube-Downloader" ]; then
    INSTALL_DIR="$(pwd)"
else
    INSTALL_DIR="$(pwd)/youtube-downloader"
fi
BIN_DIR="$HOME/.local/bin"

# Colors
RED='\033[38;2;255;0;0m'
GREEN='\033[38;2;0;230;118m'
YELLOW='\033[38;2;255;210;50m'
WHITE='\033[1;97m'
GRAY='\033[90m'
BOLD='\033[1m'
RESET='\033[0m'

# Detect local directory when invoked via file (not piped from curl)
LOCAL_DIR=""
if [ -n "$0" ] && [ -f "$0" ]; then
    CAND_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd || true)
    if [ -n "$CAND_DIR" ] && [ -f "$CAND_DIR/dl.py" ] && [ -f "$CAND_DIR/requirements.txt" ]; then
        LOCAL_DIR="$CAND_DIR"
    fi
fi

clear_screen() {
    if [ -t 1 ]; then
        printf '\033[3J\033[2J\033[H'
    fi
}

print_banner() {
    clear_screen
    printf "\n"
    printf "  ${RED}${BOLD}██╗   ██╗ ██████╗ ██╗   ██╗████████╗██╗   ██╗██████╗ ███████╗${RESET}\n"
    printf "  ${RED}${BOLD}╚██╗ ██╔╝██╔═══██╗██║   ██║╚══██╔══╝██║   ██║██╔══██╗██╔════╝${RESET}\n"
    printf "  ${RED}${BOLD} ╚████╔╝ ██║   ██║██║   ██║   ██║   ██║   ██║██████╔╝█████╗  ${RESET}\n"
    printf "  ${RED}${BOLD}  ╚██╔╝  ██║   ██║██║   ██║   ██║   ██║   ██║██╔══██╗██╔══╝  ${RESET}\n"
    printf "  ${RED}${BOLD}   ██║   ╚██████╔╝╚██████╔╝   ██║   ╚██████╔╝██████╔╝███████╗${RESET}\n"
    printf "  ${RED}${BOLD}   ╚═╝    ╚═════╝  ╚═════╝    ╚═╝    ╚═════╝ ╚═════╝ ╚══════╝${RESET}\n"
    printf "\n"
    printf "  ${WHITE}YouTube Downloader Installer${RESET} ${GRAY}(with Gofile share built-in)${RESET}\n\n"
}

run_step() {
    label="$1"
    shift
    log_file=$(mktemp /tmp/yt_install_XXXXXX.log)

    if [ -t 1 ]; then
        "$@" >"$log_file" 2>&1 &
        pid=$!
        i=0
        while kill -0 "$pid" 2>/dev/null; do
            case $((i % 10)) in
                0) sp='⠋' ;; 1) sp='⠙' ;; 2) sp='⠹' ;; 3) sp='⠸' ;; 4) sp='⠼' ;;
                5) sp='⠴' ;; 6) sp='⠦' ;; 7) sp='⠧' ;; 8) sp='⠇' ;; 9) sp='⠏' ;;
            esac
            printf "\r\033[K  ${RED}${BOLD}%s${RESET} %s..." "$sp" "$label"
            i=$((i + 1))
            sleep 0.1
        done
        set +e
        wait "$pid"
        rc=$?
        set -e
        if [ "$rc" -eq 0 ]; then
            printf "\r\033[K  ${GREEN}${BOLD}[✓]${RESET} %s\n" "$label"
            rm -f "$log_file"
        else
            printf "\r\033[K  ${RED}${BOLD}[✗]${RESET} %s\n\n" "$label"
            tail -n 20 "$log_file" || true
            rm -f "$log_file"
            exit "$rc"
        fi
    else
        printf "  [*] %s...\n" "$label"
        if "$@" >"$log_file" 2>&1; then
            printf "  [✓] %s\n" "$label"
            rm -f "$log_file"
        else
            rc=$?
            printf "  [✗] %s\n" "$label"
            tail -n 20 "$log_file" || true
            rm -f "$log_file"
            exit "$rc"
        fi
    fi
}

step_system_deps() {
    need_ffmpeg=0
    need_js=0
    command -v ffmpeg >/dev/null 2>&1 || need_ffmpeg=1
    if ! command -v node >/dev/null 2>&1 && ! command -v deno >/dev/null 2>&1; then
        need_js=1
    fi

    if [ "$need_ffmpeg" -eq 0 ] && [ "$need_js" -eq 0 ]; then
        return 0
    fi

    pkgs=""
    [ "$need_ffmpeg" -eq 1 ] && pkgs="$pkgs ffmpeg"
    [ "$need_js" -eq 1 ] && pkgs="$pkgs nodejs"

    if command -v apt-get >/dev/null 2>&1; then
        if command -v sudo >/dev/null 2>&1; then
            sudo apt-get update -y && sudo apt-get install -y $pkgs
        else
            apt-get update -y && apt-get install -y $pkgs
        fi
    elif command -v brew >/dev/null 2>&1; then
        [ "$need_ffmpeg" -eq 1 ] && brew install ffmpeg
        [ "$need_js" -eq 1 ] && brew install node
    elif command -v dnf >/dev/null 2>&1; then
        if command -v sudo >/dev/null 2>&1; then
            sudo dnf install -y $pkgs
        else
            dnf install -y $pkgs
        fi
    elif command -v pacman >/dev/null 2>&1; then
        if command -v sudo >/dev/null 2>&1; then
            sudo pacman -Sy --noconfirm $pkgs
        else
            pacman -Sy --noconfirm $pkgs
        fi
    fi
}

step_fetch_files() {
    mkdir -p "$INSTALL_DIR"
    if [ -n "$LOCAL_DIR" ]; then
        if [ "$LOCAL_DIR" != "$INSTALL_DIR" ]; then
            cp "$LOCAL_DIR/dl.py" "$INSTALL_DIR/dl.py"
            cp "$LOCAL_DIR/requirements.txt" "$INSTALL_DIR/requirements.txt"
            [ -f "$LOCAL_DIR/README.md" ] && cp "$LOCAL_DIR/README.md" "$INSTALL_DIR/README.md" || true
        fi
    else
        curl -fsSL "$BASE_URL/dl.py" -o "$INSTALL_DIR/dl.py"
        curl -fsSL "$BASE_URL/requirements.txt" -o "$INSTALL_DIR/requirements.txt"
        curl -fsSL "$BASE_URL/README.md" -o "$INSTALL_DIR/README.md" 2>/dev/null || true
    fi
}

step_python_deps() {
    if ! command -v python3 >/dev/null 2>&1; then
        echo "python3 is required but was not found." >&2
        return 1
    fi
    python3 -m pip install --upgrade -r "$INSTALL_DIR/requirements.txt" --break-system-packages 2>/dev/null || \
    python3 -m pip install --upgrade -r "$INSTALL_DIR/requirements.txt" --user 2>/dev/null || \
    python3 -m pip install --upgrade -r "$INSTALL_DIR/requirements.txt"
}

step_wire_command() {
    mkdir -p "$BIN_DIR"
    rm -f "$BIN_DIR/yt" "$BIN_DIR/share"

    cat > "$BIN_DIR/youtube" << EOF
#!/bin/sh
exec python3 "$INSTALL_DIR/dl.py" "\$@"
EOF
    chmod +x "$BIN_DIR/youtube"

    for rc in "$HOME/.bashrc" "$HOME/.zshrc" "$HOME/.profile"; do
        if [ -f "$rc" ]; then
            if ! grep -q '\$HOME/.local/bin' "$rc" 2>/dev/null; then
                printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$rc"
            fi
        fi
    done

    # Clean up installer shell scripts and requirements.txt, preserving README.md and dl.py
    rm -f "$INSTALL_DIR/install.sh" "$INSTALL_DIR/setup.sh" "$INSTALL_DIR/requirements.txt"
    if [ -n "$LOCAL_DIR" ] && [ "$LOCAL_DIR" != "$INSTALL_DIR" ]; then
        rm -f "$LOCAL_DIR/install.sh" "$LOCAL_DIR/setup.sh" "$LOCAL_DIR/requirements.txt"
    fi
}

print_banner

run_step "Checking system tools (ffmpeg & JS runtime)" step_system_deps
run_step "Installing YouTube Downloader files" step_fetch_files
run_step "Installing Python packages (yt-dlp, rich, questionary)" step_python_deps
run_step "Configuring global 'youtube' command" step_wire_command

printf "\n"
printf "  ${GREEN}${BOLD}✔ Setup complete!${RESET}\n"
printf "  ${WHITE}Start using command:${RESET} ${RED}${BOLD}youtube${RESET}\n"
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *)
        printf "  ${YELLOW}Note:${RESET} Run ${WHITE}export PATH=\"\$HOME/.local/bin:\$PATH\"${RESET} or open a new terminal.\n"
        ;;
esac
printf "\n"
