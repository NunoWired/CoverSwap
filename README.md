<p align="center">
  <img src="ports/images/CoverSwap-thumb-quadrado.png" width="360" alt="CoverSwap square cover">
</p>

CoverSwap
=========
![Version](https://img.shields.io/github/v/release/NunoWired/CoverSwap)
![Platform](https://img.shields.io/badge/platform-Batocera%20%7C%20Knulli-orange)
![Last commit](https://img.shields.io/github/last-commit/NunoWired/CoverSwap)

Version 1.2.13

App by NunoWired.

Swap your game covers on Batocera / Knulli for the covers from
[iiDB](https://iidb.iisu.network), using your own iiDB key — and, when
iiDB has nothing for a game, from [SteamGridDB](https://www.steamgriddb.com),
using your own (optional) SteamGridDB key.

CoverSwap identifies each game by the `<md5>` the Batocera scraper already
wrote in `gamelist.xml` (and by name, when the hash is unknown). It writes
the new image over the same file, with the same name and format, and keeps
the original in `images/.originais-coverswap/` of each system.

It also pastes the system's frame (iiDB `platform_border`) over each cover
and clips the cover to the frame's shape, so the square corners don't stick
out past the curve. The frame is downloaded once per system and kept in
`molduras/`; **Settings > Frames** turns it on or off (default: on).
Systems with no frame on iiDB just get the cover.

Games iiDB doesn't know, or that it isn't sure which they are, keep their
current cover and show up in `relatorio.txt`.


Image types
-----------
**Download images** has one option per type. Each downloads that type for
the chosen systems (see **Choose > Choose systems**), with progress and
cancel on the back button.

| Option | iiDB slot | It replaces the file of |
|--------|-----------|------------------------|
| Covers | `boxart` | `<thumbnail>` (with the frame on top, when frames are on) |
| iiSU Box Arts | `iisu_boxart` | `<thumbnail>` (no frame: the border is already baked in) |
| Logos | `logo` | `<marquee>` |
| Backgrounds | `background` | `<fanart>` (banner first, hero as a fallback) |
| Screenshots | `screenshot` | `<image>` |
| Icons | `icon` | — (saved to `icones/<system>/`, named after the game) |

Icons are for future theme work, and **Undo** never touches them. The app
remembers what it already downloaded (`cache.json`), per image type:
running it again only fetches what changed.


Games with no image yet
-----------------------
Since 1.2.7, a game with no field in `gamelist.xml` is downloaded too,
when it has a ROM path: the file goes to the path the Batocera/Knulli
scraper would use (`images/<rom>-thumb.png` for covers, `-marquee.png`
for logos, `-fanart.png` for backgrounds, `-image.png` for screenshots),
and the field is written into that game's `gamelist.xml` entry — with
`gamelist.xml` backed up first (`gamelist.xml.bak`) and only that field
written. A game with neither a field nor a ROM path is skipped and listed
in `relatorio.txt`.

Since 1.2.8, when fields were created the app restarts EmulationStation
itself when you exit — by killing it, not by asking it to quit. On a
clean exit EmulationStation rewrites `gamelist.xml` from memory and would
drop the new fields again, which is why downloads of Logos, Backgrounds,
Screenshots and iiSU Box Arts used to look like they never wrote to the
gamelist. The fresh EmulationStation reads the new fields and shows the
images.


Installation
------------
Since 1.2.6 CoverSwap lives in **Tools** (`roms/tools/`), next to Update
Tabs Theme. If you installed it in Ports before, updating — in the app
(**Update CoverSwap**), with the installer below, or with Update Tabs
Theme — moves it to Tools and removes the old Ports entry by itself.

### Via the Tools menu (recommended)

No SSH and no terminal, like PortMaster:

1. Download `Install.CoverSwap.sh`:
   https://raw.githubusercontent.com/NunoWired/coverswap/main/Install.CoverSwap.sh
2. Copy it to the device's shared folder on your computer
   (`\\KNULLI\share` on Windows), folder `roms/tools/` — on the device it is
   `/userdata/roms/tools/`.
3. On the device: **Start > Game Settings > Update Gamelists**, so the
   **Install CoverSwap** item shows up in **Tools**.
4. Open **Tools > Install CoverSwap** and wait. It downloads the latest
   CoverSwap from GitHub and installs everything. At the end it shows the
   result — what was installed, or the error if something failed — for a
   few seconds and closes by itself. You don't need to press anything: on
   a controller-only device there is no key to press, and the screen may
   not even appear during the installation (on the Trimui it stays black
   the whole time). The sign that it worked is the **Install CoverSwap**
   item disappearing from the **Tools** menu (step 5) and the log in
   `system/coverswap/install.log`.
5. After a successful install, the installer deletes itself: the
   **Install CoverSwap** item disappears from the **Tools** menu after
   updating the game lists. To update CoverSwap later, use **Settings >
   Update CoverSwap** inside the app (see Usage) — the installer is only needed
   again if you delete the app or want to reinstall from scratch.
6. Then open **Tools > CoverSwap**. The first time, the app's assistant
   asks for your iiDB key and tests the connection — the key is not asked
   for during installation. It also mentions the optional SteamGridDB key
   (second image source).

Details:

- The installer needs internet and the public repository to download (the
  download is done without logging in). If the download or the
  installation fails, it shows the reason on the final screen (for a few
  seconds) and the installer does **not** delete itself, so you can run it
  again.
- Everything the installer does is recorded in
  `system/coverswap/install.log` (in the shared folder, folder
  `system/coverswap/`). If something goes wrong, that's the file to look
  at — or to send to whoever is helping you.
- Files copied through the shared folder arrive without the executable
  bit, and EmulationStation needs it to run a `.sh` (the Batocera wiki
  notes that a `.sh` entry needs the executable bit). If the **Install
  CoverSwap** item doesn't open, run once via SSH:
  `chmod +x /userdata/roms/tools/Install.CoverSwap.sh`. The app's
  `CoverSwap.sh` is installed with the right bit by the installer, so the
  app itself always runs.

### With the installer via SSH (alternative)

1. Download CoverSwap: download the repository ZIP at
   https://github.com/NunoWired/coverswap (green **Code > Download ZIP**
   button) or clone with
   `git clone https://github.com/NunoWired/coverswap.git`.
2. Copy the `CoverSwap` folder to the device's shared folder on your
   computer (`\\KNULLI\share` on Windows) — on the device it appears as
   `/userdata/CoverSwap`.
3. Connect via SSH (user `root`, password `linux`) and run:

       sh /userdata/CoverSwap/instalar.sh

   (If the folder is somewhere else, pass the path:
   `sh instalar.sh /path/to/CoverSwap`.)
4. The installer copies the files to the right places (backing up anything
   that already exists as `*.bak`), asks for your iiDB key, tests the key
   on the spot and creates `key-iidb.txt`, then asks for your SteamGridDB
   key (optional — Enter skips it), tests it on the spot and creates
   `key-steamgriddb.txt`. If a `roms/tools/gamelist.xml` already exists,
   it merges the CoverSwap block into it without deleting the rest.
5. On the device: **Start > Game Settings > Update Gamelists**, so the
   item shows up in **Tools**, with cover and logo. (EmulationStation may
   overwrite `gamelist.xml` if it is open while you install; if the item
   doesn't appear, update the lists again and restart the device.)

### Manual (last resort)

1. Create your iiDB key: go to [iiSU Accounts](https://accounts.iisu.network)
   and copy the API key from your profile.
2. With the device on the network, open its shared folder on your computer
   (`\\KNULLI\share` on Windows) and copy:
   - `coverswap.py` to `system/coverswap/`
   - the contents of the `ports/` folder (`CoverSwap.sh`, `gamelist.xml`
     and `images/`) to `roms/tools/`. (The folder is still called `ports/`
     in the repository — it holds the files for the system-menu entry.) If
     you already have a `roms/tools/gamelist.xml`, don't replace it: just
     copy the CoverSwap `<game>...</game>` block into it.
   - the app images (`ports/images/CoverSwap-thumb.png`,
     `ports/images/CoverSwap-thumb-quadrado.png` and
     `ports/images/CoverSwap-marquee.png`) to `system/coverswap/` (they
     are the originals used by the **CoverSwap image** option in Settings).
3. In `system/coverswap/`, create the file `key-iidb.txt` with your key,
   on one line (see `key-iidb.txt.exemplo`). For the second source, create
   `key-steamgriddb.txt` the same way with your free SteamGridDB key
   (optional — without it, the app only uses iiDB).
4. On the device: **Start > Game Settings > Update Gamelists**, so the
   item shows up in **Tools**, with cover and logo. (EmulationStation may
   overwrite `gamelist.xml` if it is open while you copy; if the cover
   doesn't appear, copy again and restart the device.)


Usage
-----
**Tools > CoverSwap.** Up and down on the D-pad selects; the confirm
button (A) picks the option and the back button (B) goes back or exits.

- **Download images**: one option per image type (see the table above).
  Files are replaced with the same name and format, and the originals are
  kept in `images/.originais-coverswap/`, so **Undo swaps (restore
  previous covers)** puts them all back — except the icons, which
  Undo swaps never touches. Games with no image field yet follow the rule in "Games with
  no image yet" above.
- **Apply**: actions on covers already on the device.
  - **Shrink cover size (512px)**: shrinks every `*-thumb.png` cover larger
    than 512px down to 512px, same name and PNG format. Downloaded covers
    arrive at 1000x1000, and on a weak handheld EmulationStation decodes
    each one as it scrolls into view, which makes browsing the game grid
    stutter on the first pass; at 512px it stays smooth, with no visible
    loss on a small screen. The originals are kept in
    `system/covers-backup/<system>/` (never overwritten), free space is
    checked before anything is touched, and running it again after
    downloading new covers only shrinks what is new. Progress shows with
    cancel on the back button, and the end screen reports how many covers
    shrank and the size before and after. It needs PIL (Pillow) on the
    device; without it, it says so and changes nothing. `gamelist.xml`
    and the other image types (logos, backgrounds, screenshots) are never
    touched, and **Undo swaps** does not restore these originals (the
    shrink confirmation screen says so too). Restart
    EmulationStation afterwards to feel the effect. The way back is
    **Restore original cover size**, below.
  - **Restore original cover size**: puts the kept originals back over
    the shrunk covers. A cover is restored only while it is still
    shrunk (longest side up to 512px): a cover already larger than
    that — possibly re-downloaded new art — is skipped and never
    overwritten, and so is a kept original whose cover is missing.
    The confirmation shows how many will come back and how many are
    skipped; restoring consumes the kept copy, so shrinking again
    keeps a fresh one. Restart EmulationStation afterwards to see
    the covers at their original size.
  - **Apply frame to covers**: pastes the system's frame, rounded corners
    included, onto a cover that is already on the device — one game cover,
    every cover of a system at once, or a loose `.jpg`/`.png` file you
    pick in a folder browser, choosing which system's frame to use. A
    cover copied by hand as `.jpg` is found too, even when the gamelist
    has no `<thumbnail>` yet or points at a missing `.png`; framing then
    points the `<thumbnail>` at the real file, and **Undo swaps** puts
    the field back as it was. The
    composition is the same one downloads get, same name and format, so a
    `.jpg` keeps black clipped corners and a `.png` keeps them
    transparent. The original image is kept in
    `images/.originais-coverswap/` (next to the image, for a loose file),
    so **Undo swaps** restores it. Covers the app already framed are
    skipped in the whole-system run and warned about in the single ones; a
    cover framed outside the app cannot be recognized and would get a
    second frame. Restart EmulationStation afterwards to see the framed
    covers.
- **Choose**: the pickers.
  - **Choose systems**: which systems to process right now. A
    checks/unchecks, B goes back saving; with nothing checked, all
    systems are processed, as before. **Mark all** and **Unmark all** at
    the end of the list check or uncheck every system at once.
  - **Choose frame**: for a system, shows the frames iiDB has for it, one
    at a time; with no choice, the recommended frame applies. After
    choosing, run **Download images > Covers** to apply it.
  - **Choose game image**: for a system, shows its games; for a game,
    shows the covers the configured sources have for it, one at a time —
    iiDB first, then SteamGridDB when iiDB has nothing for it (or in the
    order you picked in Settings > Primary/Secondary source) — each one
    with its source. The image is applied on the spot, with the system's
    frame on top when frames are on, and saved in `cache.json`;
    **Download images > Covers** then uses the chosen image.
  Going back to a list lands on the item you just picked, instead of the
  first one, and games with no cover yet are marked `(no cover)` in the
  game list. The frame and game image picks apply only to the covers
  (`boxart`).
- **Simulate (preview only, no changes)**: shows in `relatorio.txt` what
  would be swapped, without swapping anything (covers only).
- **Undo swaps (restore previous covers)**: puts all the original files back
  (covers, logos, backgrounds and screenshots; never the icons) and
  removes the files and gamelist fields created for games with no field
  (recorded in `cache.json` when they were created, so only those are
  removed; the removals are listed in `relatorio.txt`).
- **Settings**: the app language (**Idioma / Language**: English or
  Português, default English), the **Back button** (press the button that
  goes back everywhere: menus, message screens, and to stop the download),
  **Frames** (On/Off), the **CoverSwap image** (**Rectangular** or
  **Square**: the cover shown for CoverSwap in Tools — the square one has
  the 1:1 format of the iiDB covers; applied on the spot, just update the
  game lists to see it), the **Primary source** and **Secondary source**
  (iiDB / SteamGridDB / None for the secondary) and the **SteamGridDB**
  filters (see below; the screen also shows whether the SteamGridDB key
  is set, never the key itself) and **Update CoverSwap** (see below),
  saved in `config.json` and remembered the next time you open it.

### Second source: SteamGridDB

iiDB doesn't have every game, so the app can also fetch from SteamGridDB
when iiDB has nothing for a game and type. In **Settings** you pick the
**Primary source** (iiDB / SteamGridDB, default iiDB) and the **Secondary
source** (iiDB / SteamGridDB / None, default SteamGridDB — only used when
its key exists); each type tries the primary first, then the secondary.

SteamGridDB matches by name (the exact name is preferred, and the game id
is saved in `cache.json` so the search happens once). Mapping: grids →
covers (with the frame on top, like iiDB covers), heroes → backgrounds,
logos → marquee, icons → `icones/<system>/`. Screenshots stay iiDB-only:
SteamGridDB has none. `relatorio.txt` notes the source of each image
(iiDB / SteamGridDB).

The SteamGridDB key is free (create one on the site, account preferences
page) and goes in `key-steamgriddb.txt` next to `coverswap.py` — the
installer asks for it (optional) and tests it, and the first-run assistant
mentions it.

**Settings > SteamGridDB** has the filters, all with safe defaults:

- Cover size: 600x900 rectangular, 512x512 or 1024x1024 square, or
  512x512 + 1024x1024 — both square sizes at once, in a single request.
- Style: All / Alternate / Blurred / Material / No logo / White logo. The
  style applies to covers and backgrounds; logos and icons have their own
  style sets.
- File type: All / PNG / JPG / WebP.
- Tags: Humor off, Adult content off, Untagged on.

Animated art and epilepsy are never requested. The API has no sort or
language parameter, so it answers by score. Free tier: about 500
requests/hour (not officially documented) — on a 429 the app waits once
and retries; if it keeps saying wait, it goes on with what it already
downloaded instead of freezing.

### Update CoverSwap

**Settings > Update CoverSwap** checks GitHub for a newer version (numbered versions, vX.Y.Z — the current
version shows in the main menu, under the title). The check uses the normal
GitHub page (`github.com/.../releases/latest`), not the GitHub API: the API
is limited to 60 requests per hour without login and may return 403,
blocking the check. If there is a new version, it shows the version and
what's new (when the API answers; without the release notes, the update is
offered anyway), and asks if you want to update (A updates, B cancels).

The update downloads the release, replaces `coverswap.py` (keeping the
previous one in `coverswap.py.bak`) and the app files in `roms/tools/`
(`CoverSwap.sh`, `images/`), delivers the app images to
`system/coverswap/` (`CoverSwap-thumb.png`,
`CoverSwap-thumb-quadrado.png` and `CoverSwap-marquee.png`), and restarts
the app by itself. It keeps the CoverSwap image you chose in Settings
(re-applied after the files are replaced, so a chosen square cover stays
square). It never touches `key-iidb.txt`, `config.json`, `cache.json`,
`molduras/` or the original covers. Of the gamelists it only moves the
CoverSwap entry itself from Ports to Tools (it never touches any game's
data). Without internet, it says it couldn't check. In text mode (via
SSH) there is no update option: it only exists in the app with a screen.

While swapping, the back button (B) stops the process (whatever was
already swapped stays swapped). The app finds this button in
EmulationStation's `es_input.cfg` file; on devices that don't have this
file (like the Trimui Smart Pro with Knulli), set the button in **Settings
> Back button**. With no button set, any button stops the process.

At the end, restart EmulationStation (**Start > Quit > Restart
EmulationStation**): it keeps the images in memory and only shows the new
covers after restarting. When gamelist fields were created in the run, the
app restarts it by itself when you exit instead (see "Games with no image
yet" above).

From the computer, via SSH, it also works without a screen:

    python3 /userdata/system/coverswap/coverswap.py --texto            # swap
    python3 /userdata/system/coverswap/coverswap.py --texto --simular  # simulate
    python3 /userdata/system/coverswap/coverswap.py --texto --desfazer # undo
    python3 /userdata/system/coverswap/coverswap.py --texto --reduzir  # resize covers to 512px
    python3 /userdata/system/coverswap/coverswap.py --texto --restaurar # restore original cover size


Files in `system/coverswap/`
-------------------------------
| File            | What it is                                                   |
|-----------------|--------------------------------------------------------------|
| `key-iidb.txt`  | Your iiDB key. Don't share it.                               |
| `key-steamgriddb.txt` | Your SteamGridDB key (optional second source). Don't share it. |
| `coverswap.py.bak` | Backup of the previous version, made by the in-app update. |
| `CoverSwap-thumb.png` | Rectangular cover (600x800) of the app, original kept here. |
| `CoverSwap-thumb-quadrado.png` | Square cover (800x800) of the app, original kept here. |
| `CoverSwap-marquee.png` | Logo (marquee) of the app, original kept here.        |
| `cache.json`    | What was already downloaded, per image type, and the images chosen per game (deleted by Undo). It also keeps the SteamGridDB game id per game (`sgdb_id`), so the name search happens once, and the list of files and gamelist fields created for games with no field (`criados`), so Undo can remove them. |
| `config.json`   | Language, back button, frames, chosen systems/frames, image sources (primary/secondary) and SteamGridDB filters. |
| `molduras/`     | Downloaded frames, one per system (cache).                   |
| `icones/`       | Downloaded icons, one folder per system, named after the game (kept by Undo). |
| `relatorio.txt` | Result of the last run, game by game.                        |
| `saida.log`     | Error messages, if the app closes by itself.                 |
| `install.log`   | Log of the last installation via the Tools menu (what was done and errors). |

If you still have the old key files (`chave.txt` or `chave-steamgriddb.txt`), the app
moves them to the new names by itself the next time it runs — nothing to do.


New version (how to cut a release)
-------------------------------------
The app only recognizes numbered versions, published as GitHub releases.
To cut a new version (for example, 1.2.0):

1. Change the `VERSAO` constant in `coverswap.py` to `'1.2.0'` and merge the PR
   that brings the change.
2. On GitHub, under **Releases > Draft a new release**, create the tag `v1.2.0`
   (on the `main` branch) and write in the notes what changed, in plain English
   (the first lines show in the app, on the confirmation screen).
3. Publish the release. Done: whoever opens **Update CoverSwap** will see the
   new version.

The first version is **1.0.0** (the app is already stable and the repository
is public). While no release is published, the **Update CoverSwap** option
says it couldn't check — that's normal.


About iiDB
------------
The app only uses the public iiDB API, with each user's key and within the
limits of the account's plan (when iiDB asks to wait, it waits). The iiDB terms
(section 8) allow keeping the artwork returned by the API in a personal offline library.
The key is only sent to the iiDB API, never to the image server.

About SteamGridDB
-----------------
The app only uses the public SteamGridDB API v2, with each user's own free
key (Bearer token) and within the free tier's limits (about 500
requests/hour; on a 429 it waits once and retries, then goes on with what
it already downloaded). The key is only sent to the SteamGridDB API, never
to the image server. SteamGridDB artwork is made by the community; the
app never asks for animated, epilepsy, NSFW or humor art unless the user
turns the last two on in Settings > SteamGridDB.

The CoverSwap cover and logo (`ports/images/`, drawings in `arte/`) were made for it:
the rectangular cover (`capa.svg`, 600x800) and the square one (`capa-quadrada.svg`, 800x800, in
the format of the iiDB covers), and the logo (`logo.svg`, 442x88). The installer and the in-app update
put the PNGs in `system/coverswap/`; the **CoverSwap image** option in Settings chooses which cover is shown in Tools.

Covers: [iiDB](https://iidb.iisu.network). The artwork belongs to its respective owners.
CoverSwap is not made or endorsed by iiSU; "iiDB" and "iiSU" are trademarks of iiSU LLC,
mentioned here only as the source of the covers.
