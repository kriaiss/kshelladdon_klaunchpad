<div align="center">
    <pre>
    __   .__                             .__                      .___
    |  | _|  | _____   __ __  ____   ____ |  |__ ___________     __| _/
    |  |/ /  | \__  \ |  |  \/    \_/ ___\|  |  \\____ \__  \   / __ | 
    |    <|  |__/ __ \|  |  /   |  \  \___|   Y  \  |_> > __ \_/ /_/ | 
    |__|_ \____(____  /____/|___|  /\___  >___|  /   __(____  /\____ | 
        \/         \/           \/     \/     \/|__|       \/      \/   
    </pre>
</div>
<p align="center">
    Animated macOS app launcher with list and grid views for kshell.
</p>
<p align="center">
    <img src="https://img.shields.io/badge/python-3.9+-blue?style=flat-square" alt="Python">
    <img src="https://img.shields.io/badge/platform-macOS-lightgrey?style=flat-square" alt="Platform">
    <img src="https://img.shields.io/badge/ktools-2.0.0+-brightgreen?style=flat-square" alt="ktools">
</p>

⠀

## What is klaunchpad?
klaunchpad is a `kshell` tab plugin that lets you search and launch installed macOS applications from either a compact list or a 5-column icon grid.

## Screenshots section

<div align="center">
<table>
  <tr>
    <td align="center"><b>List — Light Mode</b><br><img src="klaunchpad_light.png" alt="List Light" width="420"></td>
    <td align="center"><b>List — Dark Mode</b><br><img src="klaunchpad_dark.png" alt="List Dark" width="420"></td>
  </tr>
  <tr>
    <td align="center"><b>Grid — Light Mode</b><br><img src="klaunchpad_grid_light.png" alt="Grid Light" width="420"></td>
    <td align="center"><b>Grid — Dark Mode</b><br><img src="klaunchpad_grid_dark.png" alt="Grid Dark" width="420"></td>
  </tr>
</table>
</div>

## Features
- **Automatic App Discovery:** Finds applications across `/Applications`, `/System/Applications`, and `~/Applications` and refreshes automatically when apps are added or removed.
- **List & 5-Column Grid Views:** Click `⊞` / `☰` to animate between List View and a 5-column Grid View, keeping your preferred layout saved.
- **Keyboard-First Navigation:** Type immediately to filter, move with Arrow keys (`Up`/`Down` in list, `Up`/`Down`/`Left`/`Right` in grid), and press `Return` to open the highlighted app or top match.

## How to Use (For Users)
1. Install both `kshell` and `kshelladdon_klaunchpad` into your ktools `plugins` directory and restart ktools.
2. Open `kshell` (`Alt + Space` by default) and switch to the `launchpad` tab.
3. Start typing to filter installed apps, click `⊞` or `☰` to toggle between Grid and List layouts, navigate with Arrow keys, and press `Return` or click an icon to launch.

---

## For Developers

### 1. Architecture & Implementation
`kshelladdon_klaunchpad` mounts `LaunchpadTab(QWidget)` inside `kshell` and combines filesystem discovery, batched icon loading, and Qt property animations:

- **Tab Registration:** `Plugin` waits `200 ms` via `QTimer.singleShot(200, self.register)`, retrying every `200 ms` until `ktools.plugins["kshell"].shell` exists, then registers `LaunchpadTab` under `shell.register_tab("launchpad", "launchpad", self.widget)`.
- **App Discovery & Directory Watching:** `LaunchpadTab.load_apps()` scans `/Applications`, `/System/Applications`, and `~/Applications` plus one nested subfolder level (covering utilities folders), collecting `.app` bundles, shortcuts (`isShortcut()`), and symlinks (`isSymLink()`), deduplicating by path and sorting case-insensitively. `QFileSystemWatcher` monitors `/Applications` and `~/Applications` and debounces changes via `update_timer` (`1000 ms` single-shot) -> `load_apps()`.
- **List/Grid Layout & Batched Icons:** `refresh_list()` renders up to `100` matching entries (`app_list[:100]`) as `QToolButton` widgets inside `grid_wrap` in a `QScrollArea`. Icons missing from `icon_cache` are fetched asynchronously by `QFileIconProvider` in `pending_icon_queue` via `icon_timer` (`10 ms`, max `8` icons per tick).
- **View & Selection Animations:** `set_view_mode(mode, animate=True)` runs a `220 ms` `OutCubic` `QParallelAnimationGroup` across the first `20` buttons (applying geometry directly beyond index `19`) between List (`42 px` rows, `28 x 28` icons) and 5-column Grid (`98 px` cells, `42 x 42` icons). Arrow keys (`Up`/`Down` in list, plus `Left`/`Right` in grid) and `Return` are handled in `eventFilter()` on `self.input`, moving `selection_indicator` with a `120 ms` `OutCubic` `QPropertyAnimation`.
- **Launch & Shell Handoff:** `launch(path)` sets `win.ktools.skip_focus_restore = True`, launches `subprocess.Popen(["open", path])`, and closes the shell through `win.ktools.toggle_plugin("kshell")` (falling back to `hide_anim()` / `hide()`).
- **Theme & Reset Hooks:** Implements `reset_search()` and `update_display()` (reads `AppleInterfaceStyle` from `AppKit.NSUserDefaults` with dark-mode/view-mode style caching).

### 2. Configuration, Dependencies & Hooks
- **Manifest (`inf.json`):**
  - `name`: `"kshelladdon klaunchpad"`
  - `ktools_version`: `"2.0.0"`
  - `preserve`: `["klaunchpad.json"]`
  - `dependencies`: `[]` (requires `kshell` loaded at runtime; launches apps via macOS `open`)
- **Config File (`klaunchpad.json`):** Stored in the plugin directory with default `{"view_mode": "list"}`; saved immediately when toggling between `"list"` and `"grid"`.
- **Plugin Hooks & Cleanup (`unload()`):** `get_actions()` returns `[]`. `update_theme()` forwards to `self.widget.update_display()`. `unload()` marks `self._unloaded = True`, runs `LaunchpadTab.cleanup()` (stops `icon_timer`, `update_timer`, running `transition_group`, clears `QFileSystemWatcher` paths), unregisters `"launchpad"` via `kshell.shell.unregister_tab("launchpad")`, and schedules `deleteLater()`.
