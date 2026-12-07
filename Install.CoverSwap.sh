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
#      CoverSwap from GitHub and installs it. Run it again any time to
#      update CoverSwap to the latest version.
#
# What it does:
#   - downloads the latest CoverSwap (main branch) from GitHub
#   - runs the instalar.sh that comes with it — the same installer used
#     over SSH (copies files, merges the CoverSwap game into
#     roms/ports/gamelist.xml with a backup, makes CoverSwap.sh executable)
# The iiDB key is NOT asked here: the first time you open CoverSwap, its
# assistant asks for the key and tests the connection.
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
# NOTE on the download: it needs this repository to be public (the
# download is done without any login). Until the repository is public,
# install with instalar.sh over SSH instead (see the README).
#
# For testing only: COVER_USERDATA overrides /userdata,
# COVER_TARBALL_URL overrides the download URL, and COVER_NO_SLEEP=1
# skips the pauses at the end (so automated tests do not wait).

USERDATA="${COVER_USERDATA:-/userdata}"
TARBALL_URL="${COVER_TARBALL_URL:-https://codeload.github.com/NunoWired/coverswap/tar.gz/refs/heads/main}"

TMPDIR_ROOT="${TMPDIR:-/tmp}"


# Wait a few seconds so the message stays on screen before
# EmulationStation goes back to the menu (skipped in tests).
pausa() {
    if [ -z "$COVER_NO_SLEEP" ]; then
        sleep 5
    fi
}


# Print an error, wait so it can be read, and exit.
erro_sair() {
    echo ""
    echo "ERROR: $1"
    pausa
    exit 1
}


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
import sys, urllib.request, urllib.error
try:
    urllib.request.urlretrieve(sys.argv[1], sys.argv[2])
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

# 3. Is there network? (And is the download there?)
echo "Checking the connection..."
_rede=$(checar_rede)
case "$_rede" in
    OK)
        echo "Connection OK."
        ;;
    NOTFOUND)
        erro_sair "the CoverSwap download was not found ($TARBALL_URL). The repository may still be private — until it is public, install with instalar.sh over SSH instead (see the README)."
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
#    installation (copies files, merges the gamelist with a backup) and
#    asks for the iiDB key when there is a terminal; from the Ports menu
#    there is no terminal, so it skips the key — the CoverSwap assistant
#    asks for it the first time you open the app.
echo ""
echo "Installing CoverSwap..."
echo ""
sh "$SRC/instalar.sh" "$SRC"
_rc=$?

# 7. Clean up the temp folder either way.
rm -rf "$TMP"

if [ "$_rc" -ne 0 ]; then
    erro_sair "the installation failed (installer exited with code $_rc). Try again."
fi

# 8. What to do next.
echo ""
echo "Install CoverSwap finished."
echo ""
echo "Next steps:"
echo "  1. On the device, open the Start menu > Game Settings > Update Gamelists"
echo "     so CoverSwap appears in Ports."
echo "  2. Open Ports > CoverSwap. The first time, its assistant asks for"
echo "     your iiDB key and tests the connection."
echo "  3. Run Ports > Install CoverSwap again any time to update."
echo ""
echo "Returning to the menu..."
pausa
exit 0
