#!/bin/sh
# CoverSwap installer — Batocera / Knulli.
#
# Installs CoverSwap on the device:
#   - copies coverswap.py to /userdata/system/coverswap, together with
#     the app's own images (CoverSwap-thumb.png, the square
#     CoverSwap-thumb-quadrado.png and CoverSwap-marquee.png), so
#     Settings > Imagem do CoverSwap can apply them
#   - copies CoverSwap.sh, gamelist.xml and images/ to /userdata/roms/ports
#   - merges the CoverSwap game into roms/ports/gamelist.xml when one
#     already exists (with a backup, never replacing the whole file)
#   - asks for your iiDB API key, tests it, and saves it as key-iidb.txt
#   - asks for your SteamGridDB API key (optional, second image
#     source), tests it, and saves it as key-steamgriddb.txt
#
# How to use:
#   1. Get the CoverSwap files on the device, for example by copying the
#      CoverSwap folder to the device's shared folder (\\KNULLI\share on
#      Windows — it appears as /userdata on the device).
#   2. Connect over SSH (user root, password linux) and run:
#        sh /userdata/CoverSwap/instalar.sh
#      or pass the folder with the files as an argument:
#        sh instalar.sh /path/to/CoverSwap
#
# The keys are only sent to their own API (iiDB:
# https://iidb-api.iisu.network; SteamGridDB:
# https://www.steamgriddb.com/api/v2), the same as the app itself,
# and are never written anywhere else.
# Files that already exist are backed up as *.bak before being replaced.
#
# For testing only: COVER_USERDATA overrides /userdata, COVER_API
# overrides the iiDB API address and COVER_SGDB_API the SteamGridDB one.

USERDATA="${COVER_USERDATA:-/userdata}"
API_BASE="${COVER_API:-https://iidb-api.iisu.network/api/v1}"
SGDB_BASE="${COVER_SGDB_API:-https://www.steamgriddb.com/api/v2}"

APP_DIR="$USERDATA/system/coverswap"
PORTS_DIR="$USERDATA/roms/ports"


# Back up a file that already exists (as file.bak), and say so.
backup() {
    if [ -f "$1" ]; then
        cp "$1" "$1.bak"
        echo "Backup: $1 -> $1.bak"
    fi
}


# Move an old key file to its new name (one-time migration): when the
# new file does not exist yet and the old one does, move it and say so.
# Returns 0 when it moved a file, 1 otherwise.
migrar_chave() {
    _antiga="$1"
    _nova="$2"
    if [ ! -f "$_nova" ] && [ -f "$_antiga" ]; then
        mv "$_antiga" "$_nova"
        echo "Your existing key was moved from $_antiga to $_nova."
        return 0
    fi
    return 1
}


# Install one file, backing up the old one first.
install_file() {
    backup "$2"
    cp "$1" "$2"
    echo "Installed: $2"
}


# Test an iiDB API key against GET /me/access.
# Prints one word: OK, INVALID, WAIT, ERROR or NOTESTED.
testar_chave() {
    _chave="$1"
    _codigo=""
    if command -v curl >/dev/null 2>&1; then
        _codigo=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 \
            -H "X-API-Key: $_chave" -H 'Accept: application/json' \
            "$API_BASE/me/access" 2>/dev/null) || _codigo="000"
    elif command -v python3 >/dev/null 2>&1; then
        _codigo=$(python3 - "$API_BASE" "$_chave" <<'PYEOF' 2>/dev/null
import sys, urllib.request, urllib.error
try:
    req = urllib.request.Request(sys.argv[1] + '/me/access',
        headers={'X-API-Key': sys.argv[2], 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=20) as r:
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
        200) echo "OK" ;;
        401|403) echo "INVALID" ;;
        429) echo "WAIT" ;;
        *) echo "ERROR" ;;
    esac
}


# Ask for the iiDB key, test it, and save it as key-iidb.txt.
# An empty answer skips this step; the key can be added later by hand.
# A key saved under the old name (chave.txt) is kept and moved to the
# new name, without asking again.
configurar_chave() {
    if [ -f "$APP_DIR/key-iidb.txt" ]; then
        printf 'An iiDB key is already installed. Replace it? [y/N] '
        read -r _resp
        case "$_resp" in
            y|Y) echo "OK, let's set a new key." ;;
            *) echo "Keeping the existing key."; return 0 ;;
        esac
        backup "$APP_DIR/key-iidb.txt"
    elif migrar_chave "$APP_DIR/chave.txt" "$APP_DIR/key-iidb.txt"; then
        echo "Keeping the existing key."
        return 0
    fi
    echo ""
    echo "Your iiDB API key is needed to download covers."
    echo "Create one at https://accounts.iisu.network (your profile)."
    echo "The key is only sent to the iiDB API, never anywhere else."
    _chave=""
    while true; do
        if [ -z "$_chave" ]; then
            printf 'Paste your iiDB API key (Enter to skip): '
            read -r _chave
            _chave=$(printf '%s' "$_chave" | tr -d ' \t\r\n')
            if [ -z "$_chave" ]; then
                echo "No key set. You can add it later by creating this file:"
                echo "  $APP_DIR/key-iidb.txt"
                echo "with the key on a single line."
                return 0
            fi
        fi
        printf 'Testing the key... '
        _res=$(testar_chave "$_chave")
        case "$_res" in
            OK)
                echo "valid!"
                printf '%s\n' "$_chave" > "$APP_DIR/key-iidb.txt"
                echo "Key saved to $APP_DIR/key-iidb.txt"
                return 0
                ;;
            INVALID)
                echo "rejected by iiDB. Check the key and try again."
                _chave=""
                ;;
            WAIT)
                echo "iiDB asked to wait (rate limit). Trying again in 10 seconds..."
                sleep 10
                ;;
            NOTESTED)
                echo "could not test (no curl or python3). Saving the key untested."
                printf '%s\n' "$_chave" > "$APP_DIR/key-iidb.txt"
                echo "Key saved to $APP_DIR/key-iidb.txt"
                return 0
                ;;
            *)
                echo "network error. Check the connection and try again."
                _chave=""
                ;;
        esac
    done
}


# Test a SteamGridDB API key with a simple search.
# Prints one word: OK, INVALID, WAIT, ERROR or NOTESTED.
testar_chave_sgdb() {
    _chave="$1"
    _codigo=""
    if command -v curl >/dev/null 2>&1; then
        _codigo=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 \
            -H "Authorization: Bearer $_chave" -H 'Accept: application/json' \
            "$SGDB_BASE/search/autocomplete/mario" 2>/dev/null) || _codigo="000"
    elif command -v python3 >/dev/null 2>&1; then
        _codigo=$(python3 - "$SGDB_BASE" "$_chave" <<'PYEOF' 2>/dev/null
import sys, urllib.request, urllib.error
try:
    req = urllib.request.Request(sys.argv[1] + '/search/autocomplete/mario',
        headers={'Authorization': 'Bearer ' + sys.argv[2], 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=20) as r:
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
        200) echo "OK" ;;
        401|403) echo "INVALID" ;;
        429) echo "WAIT" ;;
        *) echo "ERROR" ;;
    esac
}


# Ask for the SteamGridDB key, test it, and save it as
# key-steamgriddb.txt. This key is optional: without it, the app
# only uses iiDB. An empty answer skips this step; the key can be
# added later by hand (or in the app's first-run assistant).
# A key saved under the old name (chave-steamgriddb.txt) is kept and
# moved to the new name, without asking again.
configurar_chave_sgdb() {
    if [ -f "$APP_DIR/key-steamgriddb.txt" ]; then
        printf 'A SteamGridDB key is already installed. Replace it? [y/N] '
        read -r _resp
        case "$_resp" in
            y|Y) echo "OK, let's set a new key." ;;
            *) echo "Keeping the existing key."; return 0 ;;
        esac
        backup "$APP_DIR/key-steamgriddb.txt"
    elif migrar_chave "$APP_DIR/chave-steamgriddb.txt" "$APP_DIR/key-steamgriddb.txt"; then
        echo "Keeping the existing key."
        return 0
    fi
    echo ""
    echo "SteamGridDB is a second source of game images (optional)."
    echo "Create a free key at https://www.steamgriddb.com (your account,"
    echo "preferences page) and the app can also fetch covers, backgrounds,"
    echo "logos and icons from there when iiDB has nothing for a game."
    echo "The key is only sent to the SteamGridDB API, never anywhere else."
    _chave=""
    while true; do
        if [ -z "$_chave" ]; then
            printf 'Paste your SteamGridDB API key (Enter to skip): '
            read -r _chave
            _chave=$(printf '%s' "$_chave" | tr -d ' \t\r\n')
            if [ -z "$_chave" ]; then
                echo "No SteamGridDB key set. The app will only use iiDB."
                echo "You can add the key later by creating this file:"
                echo "  $APP_DIR/key-steamgriddb.txt"
                echo "with the key on a single line."
                return 0
            fi
        fi
        printf 'Testing the key... '
        _res=$(testar_chave_sgdb "$_chave")
        case "$_res" in
            OK)
                echo "valid!"
                printf '%s\n' "$_chave" > "$APP_DIR/key-steamgriddb.txt"
                echo "Key saved to $APP_DIR/key-steamgriddb.txt"
                return 0
                ;;
            INVALID)
                echo "rejected by SteamGridDB. Check the key and try again."
                _chave=""
                ;;
            WAIT)
                echo "SteamGridDB asked to wait (rate limit). Trying again in 10 seconds..."
                sleep 10
                ;;
            NOTESTED)
                echo "could not test (no curl or python3). Saving the key untested."
                printf '%s\n' "$_chave" > "$APP_DIR/key-steamgriddb.txt"
                echo "Key saved to $APP_DIR/key-steamgriddb.txt"
                return 0
                ;;
            *)
                echo "network error. Check the connection and try again."
                _chave=""
                ;;
        esac
    done
}


echo "CoverSwap installer"
echo "==================="
echo ""

# 1. Are we on the device?
if [ ! -d "$USERDATA" ]; then
    echo "ERROR: $USERDATA not found."
    echo "This script must run ON the device (Batocera / Knulli) over SSH."
    exit 1
fi

# 2. Where are the CoverSwap files? The argument wins; otherwise the
#    folder the script itself is in.
if [ -n "$1" ]; then
    SRC="$1"
else
    SRC=$(dirname "$0")
fi
SRC=$(cd "$SRC" 2>/dev/null && pwd) || {
    echo "ERROR: cannot find the folder: ${1:-$(dirname "$0")}"
    exit 1
}

# 3. Check that all the files we need are there.
FALTANDO=""
for _f in coverswap.py ports/CoverSwap.sh ports/gamelist.xml \
          ports/images/CoverSwap-thumb.png ports/images/CoverSwap-thumb-quadrado.png \
          ports/images/CoverSwap-marquee.png; do
    if [ ! -f "$SRC/$_f" ]; then
        FALTANDO="$FALTANDO $_f"
    fi
done
if [ -n "$FALTANDO" ]; then
    echo "ERROR: these files are missing from $SRC:$FALTANDO"
    echo "Copy the whole CoverSwap folder to the device and run the installer again."
    exit 1
fi

# 4. The app needs python3 to run.
if ! command -v python3 >/dev/null 2>&1; then
    echo "WARNING: python3 was not found on this device. CoverSwap needs it to run."
fi

# 5. Install the app and the Ports entry.
mkdir -p "$APP_DIR" "$PORTS_DIR/images"
install_file "$SRC/coverswap.py" "$APP_DIR/coverswap.py"
install_file "$SRC/ports/CoverSwap.sh" "$PORTS_DIR/CoverSwap.sh"
chmod +x "$PORTS_DIR/CoverSwap.sh"
install_file "$SRC/ports/images/CoverSwap-thumb.png" "$PORTS_DIR/images/CoverSwap-thumb.png"
install_file "$SRC/ports/images/CoverSwap-thumb-quadrado.png" "$PORTS_DIR/images/CoverSwap-thumb-quadrado.png"
install_file "$SRC/ports/images/CoverSwap-marquee.png" "$PORTS_DIR/images/CoverSwap-marquee.png"
# The app's own images also live next to coverswap.py, so Settings >
# Imagem do CoverSwap can apply the rectangular or the square cover.
install_file "$SRC/ports/images/CoverSwap-thumb.png" "$APP_DIR/CoverSwap-thumb.png"
install_file "$SRC/ports/images/CoverSwap-thumb-quadrado.png" "$APP_DIR/CoverSwap-thumb-quadrado.png"
install_file "$SRC/ports/images/CoverSwap-marquee.png" "$APP_DIR/CoverSwap-marquee.png"
# Keep the CoverSwap image the user chose: installing overwrites
# roms/ports/images/CoverSwap-thumb.png with the rectangular master,
# so when config.json says 'quadrada', put the square one back.
# A fresh install has no config.json and keeps the rectangular one.
if [ -f "$APP_DIR/config.json" ] \
    && grep -q '"imagem_coverswap"[[:space:]]*:[[:space:]]*"quadrada"' \
        "$APP_DIR/config.json" 2>/dev/null \
    && [ -f "$APP_DIR/CoverSwap-thumb-quadrado.png" ]; then
    cp "$APP_DIR/CoverSwap-thumb-quadrado.png" "$PORTS_DIR/images/CoverSwap-thumb.png"
    echo "Kept the square CoverSwap image (from config.json)."
fi

# 6. Ports gamelist: copy it when there is none, merge the CoverSwap game
#    into it when there is one (never replace the whole file).
if [ ! -f "$PORTS_DIR/gamelist.xml" ]; then
    cp "$SRC/ports/gamelist.xml" "$PORTS_DIR/gamelist.xml"
    echo "Installed: $PORTS_DIR/gamelist.xml"
elif grep -q '<path>./CoverSwap.sh</path>' "$PORTS_DIR/gamelist.xml"; then
    echo "CoverSwap is already in $PORTS_DIR/gamelist.xml — nothing to merge."
else
    backup "$PORTS_DIR/gamelist.xml"
    BLOCO=$(mktemp 2>/dev/null || echo "/tmp/coverswap-bloco.$$")
    sed -n '/<game>/,/<\/game>/p' "$SRC/ports/gamelist.xml" > "$BLOCO"
    if awk -v blkfile="$BLOCO" '
            BEGIN { while ((getline l < blkfile) > 0) bloco = bloco l "\n" }
            /<\/gameList>/ && !feito { printf "%s", bloco; feito = 1 }
            { print }
        ' "$PORTS_DIR/gamelist.xml" > "$PORTS_DIR/gamelist.xml.novo"; then
        mv "$PORTS_DIR/gamelist.xml.novo" "$PORTS_DIR/gamelist.xml"
    else
        rm -f "$PORTS_DIR/gamelist.xml.novo"
    fi
    rm -f "$BLOCO"
    if grep -q '<path>./CoverSwap.sh</path>' "$PORTS_DIR/gamelist.xml"; then
        echo "Merged CoverSwap into $PORTS_DIR/gamelist.xml (backup: gamelist.xml.bak)."
    else
        cp "$PORTS_DIR/gamelist.xml.bak" "$PORTS_DIR/gamelist.xml"
        echo "WARNING: could not merge into $PORTS_DIR/gamelist.xml (no </gameList> found)."
        echo "Nothing was changed. Please merge the CoverSwap <game> block from"
        echo "ports/gamelist.xml into $PORTS_DIR/gamelist.xml by hand."
    fi
fi

# 7. iiDB key (tested before saving).
echo ""
configurar_chave

# 8. SteamGridDB key (optional, tested before saving).
echo ""
configurar_chave_sgdb

# 9. What to do next.
echo ""
echo "Done! CoverSwap is installed."
echo ""
echo "Next steps:"
echo "  1. On the device, open the Start menu > Game Settings > Update Gamelists"
echo "     so CoverSwap appears in Ports."
echo "  2. Open Ports > CoverSwap and enjoy."
echo ""
echo "If CoverSwap does not appear, restart EmulationStation"
echo "(Start > Quit > Restart EmulationStation) and try again."
