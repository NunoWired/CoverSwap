#!/bin/sh
# Install CoverSwap — Batocera / Knulli. Run it from the Ports menu.
#
# This is the PortMaster-style installer: no SSH, no terminal.
#
# How to use:
#   1. Download this file:
#        https://raw.githubusercontent.com/NunoWired/coverswap/main/Install.CoverSwap.sh
#   2. Copy it to the device's shared folder (\\KNULLI\share on Windows),
#      folder roms/ports/ — on the device it is /userdata/roms/ports/.
#   3. On the device: Start > Game Settings > Update Gamelists, so the
#      "Install CoverSwap" entry shows up in Ports.
#   4. Open Ports > Install CoverSwap and wait. It downloads the latest
#      CoverSwap from GitHub and installs it. At the end it shows the
#      result (what was installed, or the error) for a few seconds and
#      closes BY ITSELF — it never waits for a keypress, because a
#      handheld has no keyboard. After a successful install it deletes
#      itself, so the "Install CoverSwap" entry disappears from Ports;
#      copy the file again any time to install or update.
#
# What it does:
#   - downloads the latest CoverSwap (main branch) from GitHub
#   - runs the instalar.sh that comes with it — the same installer used
#     over SSH (copies files, merges the CoverSwap game into
#     roms/ports/gamelist.xml with a backup, makes CoverSwap.sh executable)
#   - logs everything to /userdata/system/coverswap/install.log
# The iiDB key is NOT asked here: the first time you open CoverSwap, its
# assistant asks for the key and tests the connection.
#
# The result screen uses `dialog` (the same tool Batocera's own scripts
# use, e.g. S02resize) with --timeout when it is available, on the active
# console; if there is no dialog, it prints the result and sleeps a few
# seconds instead. It NEVER waits for a key: on the Trimui the result
# screen was invisible (black screen the whole time) and the old version
# waited forever for a key nobody could press, so the installer looked
# frozen. Since the screen may not be visible at all when a port runs,
# the reliable signs of success are the "Install CoverSwap" entry
# disappearing from Ports (after updating the gamelists) and the log at
# system/coverswap/install.log.
#
# NOTE on the executable bit: files copied to the device over the network
# share arrive without the executable bit (Batocera's Samba share creates
# files as 0600), and EmulationStation needs it to launch a .sh port
# (see the Batocera wiki, systems:ports — "Don't forget to mark them as
# executable!"). If the "Install CoverSwap" entry does not start, set the
# bit once over SSH:
#   chmod +x /userdata/roms/ports/Install.CoverSwap.sh
# The installed CoverSwap.sh itself is made executable by instalar.sh,
# so the app itself always runs once installed.
#
# NOTE on the download: it is done without any login, so this repository
# must be public (it is).
#
# For testing only: COVER_USERDATA overrides /userdata,
# COVER_TARBALL_URL overrides the download URL, and COVER_NO_WAIT=1
# skips the result screen at the end (so automated tests do not wait).

USERDATA="${COVER_USERDATA:-/userdata}"
TARBALL_URL="${COVER_TARBALL_URL:-https://codeload.github.com/NunoWired/coverswap/tar.gz/refs/heads/main}"

TMPDIR_ROOT="${TMPDIR:-/tmp}"

# Full log of this run (everything the installer prints).
LOG="$USERDATA/system/coverswap/install.log"

# Files used to pass the result from the installer (which runs in a
# pipeline, so it cannot set variables for the code after it) to the
# part that shows the final screen.
_STATUS_FILE="$TMPDIR_ROOT/coverswap-install-status.$$"
_SUMMARY_FILE="$TMPDIR_ROOT/coverswap-install-summary.$$"

# Path of this script, so it can delete itself after a successful install.
SCRIPT_PATH="$(cd "$(dirname "$0")" 2>/dev/null && pwd)/$(basename "$0")"

# dialog needs TERM; EmulationStation may launch ports without it.
: "${TERM:=linux}"

# The visible console, following Batocera's own scripts (S02resize):
# fgconsole tells which tty is active; fallback is tty1, then /dev/tty.
console_ativa() {
    _n=""
    if command -v fgconsole >/dev/null 2>&1; then
        _n=$(fgconsole 2>/dev/null)
    fi
    if [ -n "$_n" ] && [ -c "/dev/tty$_n" ]; then
        echo "/dev/tty$_n"
    elif [ -c /dev/tty1 ]; then
        echo "/dev/tty1"
    elif [ -c /dev/tty ]; then
        echo "/dev/tty"
    else
        echo ""
    fi
}
CONSOLA=$(console_ativa)


# Download a URL to a file. Tries curl, then wget, then python3.
# Prints nothing; returns 0 on success.
baixar() {
    _url="$1"
    _dest="$2"
    if command -v curl >/dev/null 2>&1; then
        curl -sL -f --max-time 60 -o "$_dest" "$_url" 2>/dev/null
        return $?
    elif command -v wget >/dev/null 2>&1; then
        wget -q -T 60 -O "$_dest" "$_url" 2>/dev/null
        return $?
    elif command -v python3 >/dev/null 2>&1; then
        python3 - "$_url" "$_dest" <<'PYEOF' 2>/dev/null
import sys, urllib.request
try:
    with urllib.request.urlopen(sys.argv[1], timeout=60) as r, open(sys.argv[2], 'wb') as f:
        f.write(r.read())
except Exception:
    sys.exit(1)
PYEOF
        return $?
    else
        return 1
    fi
}


# Check the download URL with a HEAD request.
# Prints one word: OK, NOTFOUND, NONET or NOTESTED.
checar_rede() {
    _codigo=""
    if command -v curl >/dev/null 2>&1; then
        _codigo=$(curl -s -o /dev/null -I -w '%{http_code}' --max-time 15 \
            "$TARBALL_URL" 2>/dev/null) || _codigo="000"
    elif command -v wget >/dev/null 2>&1; then
        if wget -q --spider --timeout=15 "$TARBALL_URL" 2>/dev/null; then
            _codigo="200"
        else
            _codigo="000"
        fi
    elif command -v python3 >/dev/null 2>&1; then
        _codigo=$(python3 - "$TARBALL_URL" <<'PYEOF' 2>/dev/null
import sys, urllib.request, urllib.error
try:
    req = urllib.request.Request(sys.argv[1], method='HEAD')
    with urllib.request.urlopen(req, timeout=15) as r:
        print(r.status)
except urllib.error.HTTPError as e:
    print(e.code)
except Exception:
    print('000')
PYEOF
)
    else
        echo "NOTESTED"
        return 0
    fi
    case "$_codigo" in
        200|301|302) echo "OK" ;;
        404) echo "NOTFOUND" ;;
        000|"") echo "NONET" ;;
        *) echo "NONET" ;;
    esac
}


# Save the final summary and the exit status, so the part after the
# pipeline can show the result on screen.
guardar_resultado() {
    printf '%s' "$2" > "$_SUMMARY_FILE" 2>/dev/null
    printf '%s' "$1" > "$_STATUS_FILE" 2>/dev/null
}


# Build the final summary text (success or failure) and save it.
resumo_final() {
    if [ "$1" -eq 0 ]; then
        _resumo="CoverSwap installed successfully!

Open Ports > CoverSwap to use it.
The first time, its assistant asks for
your iiDB key and tests the connection.

This installer will now delete itself.
To install or update again, copy
Install.CoverSwap.sh to roms/ports/ again.

This window closes by itself in a few seconds.
Full log: $LOG"
    else
        _resumo="CoverSwap installation FAILED.

$2

The installer was NOT deleted, so you
can run it again from Ports.

This window closes by itself in a few seconds.
Full log: $LOG"
    fi
    guardar_resultado "$1" "$_resumo"
}


# Print an error, save the final summary, and stop the installation.
# The result screen is shown by the part after the pipeline.
erro_sair() {
    echo ""
    echo "ERROR: $1"
    resumo_final 1 "$1"
    exit 1
}


# Show the final summary on screen for a few seconds, then close by
# itself — it NEVER waits for a keypress. A handheld has no keyboard,
# and on the Trimui the result screen was invisible (black screen the
# whole time), so the old version waited forever for a key nobody could
# press and the installer looked frozen. Uses dialog with --timeout
# when available, otherwise plain text + sleep.
mostrar_resumo() {
    _texto="$1"
    if [ -z "$COVER_NO_WAIT" ]; then
        if command -v dialog >/dev/null 2>&1 && [ -n "$CONSOLA" ]; then
            # --timeout closes the box by itself after 10 seconds, with
            # or without a keypress. Whatever dialog returns (OK pressed,
            # timeout, or error), we are done — never fall through to
            # another wait.
            dialog --timeout 10 --title "CoverSwap installer" --msgbox "$_texto" 19 66 < "$CONSOLA" > "$CONSOLA" 2>&1
            clear > "$CONSOLA" 2>/dev/null || true
            return 0
        fi
        # No dialog: print the result (to the screen and to the console,
        # if there is one) and pause 10 seconds. sleep always ends by
        # itself — no read, because dash's read has no -t and a plain
        # read would wait forever.
        printf '%s\n\nClosing by itself in a few seconds...\n' "$_texto"
        if [ -n "$CONSOLA" ]; then
            printf '%s\n\nClosing by itself in a few seconds...\n' "$_texto" > "$CONSOLA" 2>/dev/null || true
            clear > "$CONSOLA" 2>/dev/null || true
        fi
        sleep 10
    fi
}


main() {
    echo "Install CoverSwap"
    echo "================="
    echo ""

    # 1. Are we on the device?
    if [ ! -d "$USERDATA" ]; then
        erro_sair "$USERDATA not found. This installer must run ON the device (Batocera / Knulli)."
    fi

    # 2. Do we have a way to download?
    if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1 \
            && ! command -v python3 >/dev/null 2>&1; then
        erro_sair "no curl, wget or python3 found on this device. Cannot download CoverSwap."
    fi
    if ! command -v tar >/dev/null 2>&1; then
        erro_sair "tar was not found on this device. Cannot unpack CoverSwap."
    fi

    # A "please wait" box, so the screen is not just black while the
    # installer downloads and installs (dialog draws on the console,
    # like Batocera's own scripts do).
    if command -v dialog >/dev/null 2>&1 && [ -n "$CONSOLA" ]; then
        dialog --infobox "Installing CoverSwap...\nPlease wait." 5 40 < "$CONSOLA" > "$CONSOLA" 2>&1
    fi

    # 3. Is there network? (And is the download there?)
    echo "Checking the connection..."
    _rede=$(checar_rede)
    case "$_rede" in
        OK)
            echo "Connection OK."
            ;;
        NOTFOUND)
            erro_sair "the CoverSwap download was not found ($TARBALL_URL). Check the README for the current install instructions."
            ;;
        NOTESTED)
            echo "Could not test the connection. Trying the download anyway..."
            ;;
        *)
            erro_sair "no network connection (could not reach $TARBALL_URL). Check the Wi-Fi and run Install CoverSwap again."
            ;;
    esac

    # 4. Download the latest CoverSwap (main branch) to a temp folder.
    TMP=$(mktemp -d "$TMPDIR_ROOT/coverswap-install.XXXXXX" 2>/dev/null) || {
        TMP="$TMPDIR_ROOT/coverswap-install.$$"
        mkdir -p "$TMP" || erro_sair "could not create a temp folder ($TMP)."
    }
    TGZ="$TMP/coverswap.tar.gz"
    echo "Downloading the latest CoverSwap..."
    if ! baixar "$TARBALL_URL" "$TGZ" || [ ! -s "$TGZ" ]; then
        rm -rf "$TMP"
        erro_sair "the download failed. Check the Wi-Fi and run Install CoverSwap again."
    fi

    # 5. Check the download really is a CoverSwap tarball with instalar.sh.
    if ! tar -tzf "$TGZ" 2>/dev/null | grep -q '/instalar.sh$'; then
        rm -rf "$TMP"
        erro_sair "the downloaded file is not a valid CoverSwap package (no instalar.sh inside). Try again."
    fi
    echo "Download OK. Unpacking..."
    tar -xzf "$TGZ" -C "$TMP" || {
        rm -rf "$TMP"
        erro_sair "could not unpack the download. Try again."
    }
    SRC=""
    for _d in "$TMP"/*/; do
        if [ -f "${_d}instalar.sh" ]; then
            SRC="$_d"
            break
        fi
    done
    if [ -z "$SRC" ]; then
        rm -rf "$TMP"
        erro_sair "could not find instalar.sh in the download. Try again."
    fi

    # 6. Run the installer that came with the download. It does the whole
    #    installation (copies files, merges the gamelist with a backup).
    #    It is called with stdin from /dev/null, so it never waits for an
    #    answer: from the Ports menu there is no keyboard to answer with.
    #    When a key is already installed it is kept; when there is none,
    #    no key is set — the CoverSwap assistant asks for it the first
    #    time you open the app.
    echo ""
    echo "Installing CoverSwap..."
    echo ""
    sh "$SRC/instalar.sh" "$SRC" < /dev/null
    _rc=$?

    # 7. Clean up the temp folder either way.
    rm -rf "$TMP"

    if [ "$_rc" -ne 0 ]; then
        erro_sair "the installation failed (installer exited with code $_rc). Try again."
    fi

    # 8. Done. The summary is shown on screen by the part after the
    #    pipeline (and written to the log); it shows for a few seconds
    #    and closes by itself.
    resumo_final 0 ""
    exit 0
}


# Run the installer. Everything it prints goes to the log file as well
# as to the screen (tee), so a failure can be diagnosed afterwards.
# The log folder is only created when /userdata exists: creating it
# first would make the "are we on the device?" check pass anywhere.
if [ -d "$USERDATA" ] && mkdir -p "$USERDATA/system/coverswap" 2>/dev/null; then
    main 2>&1 | tee "$LOG"
else
    main 2>&1
fi

_RC=$(cat "$_STATUS_FILE" 2>/dev/null)
case "$_RC" in
    ''|*[!0-9]*) _RC=1 ;;
esac
_RESUMO=$(cat "$_SUMMARY_FILE" 2>/dev/null)
if [ -z "$_RESUMO" ]; then
    if [ "$_RC" -eq 0 ]; then
        _RESUMO="CoverSwap installed successfully!

Full log: $LOG"
    else
        _RESUMO="CoverSwap installation FAILED.

Full log: $LOG"
    fi
fi
printf '%s\n' "$_RESUMO" >> "$LOG" 2>/dev/null || true
mostrar_resumo "$_RESUMO"

# On success the installer deletes itself, so the "Install CoverSwap"
# entry disappears from Ports after updating the gamelists. On failure
# it stays, so it can be run again.
rm -f "$_STATUS_FILE" "$_SUMMARY_FILE"
if [ "$_RC" -eq 0 ] && [ -f "$SCRIPT_PATH" ]; then
    rm -f "$SCRIPT_PATH"
fi
exit "$_RC"
