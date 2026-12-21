# Echo VLC 0.3.3 — Obsidian

[Keiko Linux Lab](../../README.md) / Applications

A YouTube audio streaming player with an Obsidian-style Qt desktop,
local playlist database, favourites, history, covers, shuffle/repeat,
playlist import/export and VLC playback. The 0.3.3 interface includes
a Close button and keeps the currently playing track highlighted in
teal, independently of selection.

## Installation and launch

Start as your normal desktop user. Native Linux dependencies:
Python 3 (with venv), VLC/libVLC and playback plugins, FFmpeg, and Deno
as yt-dlp's JavaScript runtime. A working graphical session is needed.

```bash
bash install.sh --dry-run
# Arch / EndeavourOS: optional native package transaction, explicit opt-in.
bash install.sh --system --dry-run
# After checking Arch news, mirrors, disk space and backups:
# bash install.sh --system --apply
# If native dependencies are installed already:
bash install.sh --apply
bash start.sh --check
bash start.sh
```

On other distributions install their VLC/libVLC, relevant playback
plugins, FFmpeg, Deno and Python venv packages using the native package
manager, then run install.sh --apply. The package names differ. See
[yt-dlp EJS](https://github.com/yt-dlp/yt-dlp/wiki/EJS) for supported
JavaScript runtimes. Arch's VLC plugins are split into packages; the
optional system install uses the official vlc-plugins-all metapackage.

The installer creates a separate .venv, installs requirements.txt with
that interpreter, checks imports, libVLC and pip dependencies, and
registers a per-user desktop launcher (Rofi: rofi -show drun). It never
uses system-wide pip. By default neither the installer nor start.sh
installs packages. For an explicit setup then launch, use
`bash start.sh --setup`; native packages must already be installed.
After moving the program, run install.sh --apply again to update the
launcher; it backs up an old Echo launcher before replacement. If an Arch
Python upgrade invalidates .venv, close the app, rename the old .venv
to a backup, then repeat setup. Do not copy virtual environments between
machines.

Optional --upgrade with --apply updates Python requirements in the
local environment. The in-app yt-dlp update button now asks for
confirmation and is restricted to virtual environments. Restart after
updating yt-dlp; the app waits for its update to finish before closing.

## Data and playlists

The existing music library, favourites and history remain in
$XDG_DATA_HOME/echo-vlc or ~/.local/share/echo-vlc, including
library.sqlite3 and cached covers. Back up that directory with the
application closed before upgrading. No migration of existing personal
data is performed by repository updates.

YouTube Mix: an RD list with a valid video ID is normalized to a watch
URL. Other Mix types and availability depend on YouTube. When importing
a playlist, select which tracks to add and the destination (library or
new/existing playlist). Cancellation takes effect after the current
network request; saved tracks remain. Totals exclude unknown durations.

Own playlists support creation, rename, copy, delete, reordering,
membership changes and export. Ctrl/Shift enables multiple selection.
Delete or right-click acts on the selection. Removing from an individual
playlist removes only membership; removing from the library removes all
memberships. Playback order follows the view at playback start. Import
accepts multiple YouTube links in supported list files. Media is
streamed, not permanently downloaded by this player.

> Testing: Bash/Python syntax, URL normalization, launcher validation
> and simulated dependency checks. The user-approved 0.3.3 interface
> and original streaming engine are preserved. Live Qt/VLC playback,
> YouTube availability and installing real dependencies still require
> testing on the target Linux desktop.
