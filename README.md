# A5 Image Viewer

A fast, Windows-oriented image browser, fullscreen viewer, and lightweight
editor written in Python with PyQt6 and Pillow.

## Design priorities

The leading directive was not a vast number of features, but stability and
responsiveness, even under heavy system, GPU, and VRAM load from local AI or
games. My previous favorite viewer was freezing and crashing. The features grew
nonetheless into a personal best-of, but only under that guiding rule.

- Very low or no VRAM use was paramount throughout. It works quickly and
  flawlessly for me even while ComfyUI uses 100% of the VRAM and 50% of RAM.
- The minimum necessary dependencies, for size and stability. When in doubt,
  fancy feature ideas were dropped, such as more image-adjustment options.
- A functional UI with three themes: Dark, Medium Dark, and Light.
- The UI, shortcuts, and choice of available features are very much my personal
  best-of, focused on fast, one-button workflows.
- Adjustable CPU and RAM use for thumbnail mode, without going overboard on
  settings.
- Basic file-manager options: rename, create a folder, and open in Explorer.
- Fast copying options: Copy To, Move To, remembered paths, visual conflict and
  renaming dialogs, automatic renaming, clipboard operations, and drag and drop.
- AVIF viewing and thumbnails, including AVIF images saved with a `.jpg` filename.
- Single-key shortcuts, shown in the context menus and the About (F1); Hold ALT to bypass them and jump to the letter instead. 
- A fast and efficient Crop Board for cropping many images quickly. Its internal
  behavior and UI are very much based on my priorities.
- CPU-based image adjustments for size and appearance, with a simple functional
  UI and conveniences such as preserving settings between images.
- Batch conversion and batch renaming of images.
- Optional automatic naming and numbering for Crop Board and Image Adjust.

Because I use Windows, it was the priority. No precautions were taken to make
the application Linux-compatible despite its Python base, although making most
features work there should not be an enormous job.

## Quick start (Windows)

Download the current files from the
[latest GitHub release](https://github.com/A5Projects/A5-Image-Viewer/releases/latest):

1. Use `A5ImageViewer-Portable.exe` without installation. It keeps settings
   and folder history in `config.json` beside the EXE. The optional thumbnail
   cache uses Local AppData by default; change its location or turn off
   **Save thumbnails to disk** in **Settings → Thumbnails**.
2. Use `A5ImageViewer-Setup.exe` for a classic installer with optional
   Windows application and file-association integration.
3. To run from source, use `run.bat`. It creates the Python environment and
   installs dependencies on its first run, then starts the application. This
   requires Python 3 on `PATH`.

Download filenames stay the same between releases. The release tag and About
window identify the update. Neither executable requires Python.

Settings offers ten themes, including the original Dark, Medium Dark, and
Light. Switching takes effect without restarting.

If the September 22 download fails on startup with a `QtWidgets` DLL error,
download the corrected release (`v1.0.0-20260922.1` or later) and run Setup
again, or replace the portable EXE. Setup preserves your `config.json`.

## Screenshots

The interface should be familiar to anyone who has used an image viewer. Check
the context menus for the available shortcuts.

<img width="930" height="640" alt="A5 Image Viewer main window" src="https://github.com/user-attachments/assets/14fff3f1-9cf7-4db5-8501-9e4719f89133" />
<img width="700" height="450" alt="A5 Image Viewer adjustment board" src="https://github.com/user-attachments/assets/25185f12-ec5c-4368-8480-b4397875b543" />
<img width="400" height="300" alt="A5 Image Viewer crop board" src="https://github.com/user-attachments/assets/3859876b-8839-4f0c-ac84-5fe63f8ee458" />

## Personal note and disclaimer

This was created over a long time using ChatGPT and Codex. It will also be
maintained on GitHub with their help, but changes will only ever come from me;
there is no automated development running.

It began as a personal project because I started using local AI tools and my
image viewer of choice was crashing and freezing constantly. It was intended as
a personal image-viewer and editor best-of for my needs, but it has grown into a
real alternative.

I have no intention, now or in the future, of rivaling the feature and option
richness of larger projects such as FastStone, XnView, IrfanView, ACDSee, and
similar applications. These amazing professional projects will remain much
larger, more complete, and more flexible packages. This is essentially a very
personal best-of inspired by them and optimized for stability above everything
else.

It is an ongoing project, and sensible ideas, additions, and fixes are welcome.
The technical documentation below will likely be maintained and extended with
AI assistance.

## Installation

### Portable build

Place `A5ImageViewer-Portable.exe`
in any writable folder. No Python installation is required. The application
stores its `config.json` in that folder.

### Installer

Run `A5ImageViewer-Setup.exe`. The destination folder is
selectable. Windows integration and supported image-file associations are
optional installer choices. No Python installation is required.

The distributed executables are currently unsigned. Windows SmartScreen or
some antivirus products may therefore show a warning, particularly for the
single-file portable build. Download builds only from this repository's
Releases page.

### Run from source

The convenient launcher creates `.venv`, installs the runtime dependencies, and
starts the application:

```powershell
.\run.bat
```

The equivalent manual commands are:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

Application preferences and recent paths are stored in the local `config.json`.
That file is intentionally not tracked.

Open **Settings → About…** or press **F1** for GitHub links, shortcuts grouped
by window, the GPLv3 license, and the offline changelog. F1 opens the relevant
shortcut section in the browser, viewer, Crop, Adjust, or Settings. About's
**Disable F1 shortcut** checkbox applies immediately and is remembered; the
Settings button stays available. Release history is also in [CHANGELOG.md](CHANGELOG.md).
**Check for updates** in About contacts GitHub only when clicked, then displays
whether a newer release is available. It never checks automatically or downloads
anything; use the existing Releases link to get an update.

Use the app-icon **New instance** button on the toolbar or **Ctrl+Shift+N** to open the current
folder in another independent application instance. Folder context menus in
the thumbnails, directory tree, favorites, and quick access also offer
**Open in new instance**. This works in installed and portable builds; closing
the original instance leaves the new one running. Instances share saved
preferences, but browse independently. The config file is closed between
reads/writes; sequential settings changes are preserved, with no coordination
for simultaneous writes.

## Windowed viewing and caption files

The **Filter** field matches all space-separated words in a filename, including
its extension, in any order and without case sensitivity. For example,
`krea2 345 png` matches `krea2_scene_345.png`. It filters the existing browser
view; enabled folders remain visible for navigation. Clear the field to show
all files allowed by the Show options.
Filtering also narrows the thumbnail selection. Delete, clipboard actions, and
batch operations act on the selected items that are visible in the browser.
Sort by name, date, file size, or type from the toolbar or the thumbnail
right-click menu. **Date ↑** shows oldest first and **Size ↑** shows smallest
first. Right-clicking the thumbnail view also offers **Create New Folder**,
including in empty folders.

Favorites, Desktop, Documents, Downloads, Pictures, and Videos each remember
their last sort order across restarts. The favorites list opens tall enough for
up to 12 entries in two columns. Scroll for more or drag the divider to resize it.

With the thumbnail browser focused, **Alt+letter** or **Alt+0–9** selects the
next visible file or folder whose name starts with that character. Repeating
the shortcut cycles through matches in the current order and wraps around.
It respects the current filter. Plain-letter actions such as H for horizontal
flip remain unchanged; **Shift+letter** also works as an alternative.

The **Back**, **Forward**, and **Up** arrow buttons beside the address field
navigate folder history or open the parent folder. Their tooltips show the
existing keyboard shortcuts. These buttons are compact, and the address field
can shrink in narrow windows even when the folder history contains long paths.

In **Settings → Folder history**, choose how many visited folders the address
bar remembers and how many destinations **Copy To** and **Move To** share.
Both default to 30. Lowering a limit keeps the most recently used folders.
The address dropdown also remembers offline folders. A5 checks availability
when you open a saved path, so disconnected drives do not delay loading the list.

**Copy To** and **Move To** have **Recent Folders** and **Favorites** tabs. Pick
a folder to fill the destination, or double-click it to confirm. Hover over a
long destination to see its full path. The dialogs share the last size you
set while A5 is running.

Renaming briefly retries if an image reader still has the file open. The Rename
window stays responsive, and Cancel stops further attempts. Name collisions keep
the attempted name editable in the same dialog.

In Settings, **Default image view** offers Fullscreen, Windowed, or Remember last
used. Press **F11** in the image viewer (or use its context menu) to switch modes.
Windowed viewing has the standard Windows border and controls; restore it to
resize or move it to another monitor. Its size, position, monitor, and maximized
state are remembered. Fullscreen remains the default for existing settings.

**Default image zoom** applies whenever you open or advance to an image in either
viewer mode. Choose **Fit image to window** (default), **Original size (100%)**,
**Fit smaller images only** to enlarge small images, or **Fit larger images only**
to shrink images that exceed the viewing area. The other images open at 100%.

In either viewer mode, **Space** advances to the next image. **Backspace** or
the context-menu **Show in browser** action selects and scrolls to the displayed
image in the thumbnail browser without closing the viewer. Escape still returns to the image where
viewing started; Enter or a left double-click closes on the displayed image,
using the same save/discard/cancel handling. The filename/resolution
overlay stays fixed in the top-left corner while zooming and panning.
The viewer context menu uses compact spacing; additional next/previous-image
shortcuts are listed in tooltips. There is no top-right Show in browser button.

Crop Board provides **+ / -**, **Ctrl+mouse wheel**, **\*** (Fit), and **/**
(actual size) zoom controls. Right-drag pans; left-drag selects a crop. Moving to
another image resets zoom to Fit and retains the existing prefetch path.
**Crop to File** (F) with **Auto** off opens a folder picker at the last manual
destination, remembered across restarts (initially the current image's folder).
With Auto on, it saves immediately beside the current image, regardless of the
last manual destination. Both modes preserve the image format and use the next
available `name_crop.ext`, `name_crop2.ext`, and so on in the chosen folder.
Crop Board and the image viewer use one selection outline with visible resize
handles; the extra outer selection frame has been removed.

Both editors support rotation by a signed number of degrees: **+** clockwise,
**−** counter-clockwise (including fractional degrees). Image Adjust has a degree
field and **Rotate** button in its bottom row. Click Rotate or press Enter in the
field to set the absolute angle from the original orientation: applying 70° after
30° sets it to 70°. Applying 0° removes rotation while keeping all other adjustments.
Rotation is applied after resizing, with a small preview and full-resolution saving.
Crop Board has a **Rotate by angle…** symbol and context-menu entry. Rotation
clears the current crop box; Undo restores both the previous image and box.
Draw a new box to crop the rotated result. The canvas expands to keep the whole
image, using black corners for opaque images and transparency for alpha images.
Neither editor saves the rotation until you use its normal save controls.

Closing **Image Adjust** with unsaved edits offers **Save**, **Discard**, and
**Cancel**. The checkbox remembers the chosen close action for the current app
session. Save follows the usual overwrite or save-a-copy controls. A failed or
cancelled save keeps the editor open. Crop Board and Image Adjust automatically
keep the embedded ComfyUI prompt and workflow when saving PNG or WebP copies
or overwriting the original. Adjust can also save a PNG as WebP with the same
workflow and compact prompt summary as Batch Convert, or restore a WebP's
graphs as PNG text. Saving an adjusted JPEG composites transparency onto white.

Settings provides **Maximum decoded image size** under Resource Usage, defaulting
to **1,024 MiB** (adjustable from 64 to 65,536 MiB). This is a per-image decoding
limit, not a limit on total application memory. Preview, fullscreen/windowed
viewing, Crop, and Adjust explain when an image exceeds it and suggest raising
the setting. Adjust also checks the output dimensions before exporting. Batch
Convert and Rotate report files over the limit and continue with the next file.
Images above **256 MiB decoded**
are skipped by viewer/Crop preloading and loaded only when opened; ordinary
images retain preloading.

When you return to a folder or press F5, A5 checks its file listing and reuses
cached image thumbnails, including those from previous sessions when disk
caching is enabled. New and changed images are decoded
again. Scrolling brings cached thumbnails into view on demand. The first visit
also compresses small previews in the background for later use.

F5 keeps the surviving selection and scroll position. Ctrl+F5 rebuilds the
current folder's thumbnails, including files edited with their original size
and timestamp. Folder scanning runs in the background. Scrolling gives the
visible images first priority, then nearby images, then the rest of the
filtered list moving down and wrapping to the top. Opening a preview or
viewer image briefly pauses new thumbnail reads.

The in-memory thumbnail history uses up to a quarter of the thumbnail RAM budget in
**Settings → Resource Usage**, capped at 256 MiB. Older entries are evicted as
it fills. Changing the thumbnail size reuses the cached previews.

The separate disk cache starts with a 1 GiB limit and stores static image
thumbnails in `%LOCALAPPDATA%\A5ImageViewer\thumbnails.db`. In
**Settings → Thumbnails** you can see its usage, change the limit or folder,
clear the cache, or turn it off. RAM caching still works when disk caching is off.

Grid thumbnails and folder mosaics share the configured worker count, including
when you switch folders during loading. A5 also estimates the RAM each decode
will need. On the Conservative preset, for example, it aims for 128 MiB of
simultaneous decode work. A larger image that Qt can read runs on its own.

Turn on **Settings → Thumbnails → Animate GIFs** to play GIFs in the grid and
the bottom-left preview. Check **Only in preview** to play just the selected
GIF. Playback is off by default. Up to 32 visible GIF thumbnails can play at
once within a shared 128 MiB animation budget. Larger GIFs can still play in
the preview, which has its own budget of up to 256 MiB. GIFs that exceed the
available animation budget show a still image.

**Show → Videos** starts off each time you launch A5. Enabling it allows
hardware-accelerated video thumbnails and previews. Turning it off cancels
pending video requests and releases the video player.

**Smooth downscaling** in Settings is enabled by default for the preview and
fullscreen/windowed image viewer. It uses CPU rendering below 100% zoom;
100% and larger remain unsmoothed. It can be disabled, and does not enable GPU
acceleration or change the source pixels.

Selected folders in the thumbnail view can be deleted with **Del** (Recycle Bin)
or **Shift+Del** (permanent), after confirmation. Folder contents are included.

To work with captioned datasets, enable **Show > Text files (.txt)**. Select images
and captions together for Copy To, Move To, or clipboard operations, with the
usual filename-conflict choices. TXT files show a file icon without a preview;
double-click opens the associated application. Text visibility resets to off
when the application restarts, and captions are selected manually.

## Batch conversion with ComfyUI metadata

Select the images, open **Batch Convert / Rotate**, choose **WebP**, and check
**Keep ComfyUI workflow and compact prompt summary**. A5 copies the PNG's
embedded `workflow` and API `prompt` into the WebP so ComfyUI can recover them.
It also writes the Local Media Tools summary for the standalone prompt extractor,
including the positive and negative prompts and any generation settings it
recognizes. Either graph can be preserved independently. The compact summary
also recognizes supported InvokeAI and A1111 generation settings.

This option is off by default. It works on selected still images and skips
animated inputs. A PNG without generation data converts normally. A5 checks the
written metadata before replacing the destination. **Delete original** also
checks that the WebP pixels can be decoded before removing the source.
**Stop after this file** keeps completed conversions.

With the ComfyUI option off, Batch Convert can save animated GIFs and animated
WebPs as WebP. It checks the output frames, their timing, and the playback
repeat count before replacing the destination or deleting the original.
Unsupported multi-frame conversions are skipped.

## Building Windows executables

Run `build-exe.bat` for the portable executable or `build-installer.bat` for the
installer. On first use, either script creates the root `.venv` and installs the
dependencies in `requirements-build.txt`. The installer build also requires
Inno Setup 6 or 7.

Build results are written to the local `output_exe` directory. That directory is
ignored by Git; distributable builds belong on the GitHub Releases page.
The portable build creates `!A5ImageViewer.exe` and an identical
`A5ImageViewer-Portable.exe` release copy. The installer build creates
`A5ImageViewer-Setup.exe`. Download filenames stay the same between releases;
the release tag and in-app About window identify the update.

The build scripts invoke PyInstaller directly. The local `PyToExe` directory and
third-party conversion frontend are not used or included.

## Testing

The test suite uses Python's standard `unittest` runner:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -q
```

For architecture, module ownership, performance constraints, configuration,
Windows integration, testing strategy, and release maintenance, see
[DEVELOPMENT.md](DEVELOPMENT.md).

## Feedback

Use the GitHub Issues page for bug reports and focused feature suggestions.
Please include the Windows version, the build type, and clear reproduction steps
for bugs.

## License

Copyright (C) 2026 A5Projects.

Licensed under the GNU General Public License version 3. This keeps distributed
versions of the application and their source available under the same terms as
the GPL edition of PyQt6. See [LICENSE](LICENSE).

### Touchpad folder navigation

A deliberate two-finger horizontal swipe over the thumbnail area navigates folder
history once per swipe. Vertical scrolling remains unchanged. Dedicated keyboard
Back/Forward keys also navigate history, alongside Alt+Left/Right and mouse buttons.
Swipe direction follows the system scrolling direction. Folder-tree scrolling,
text fields and image panning retain their existing behaviour.

Opening image view with Enter ignores duplicate Enter presses for half a second.
This also covers keypad Enter and mouse buttons mapped to Enter; Escape remains immediate.
