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
    App launcher addon for kshell.
</p>
<p align="center">
    <img src="https://img.shields.io/badge/python-3.12+-blue?style=flat-square" alt="Python">
    <img src="https://img.shields.io/badge/platform-macOS-lightgrey?style=flat-square" alt="Platform">
</p>

⠀

## What is klaunchpad?

`klaunchpad` is an application launcher that mounts directly into your `kshell` dashboard. It provides a lightning-fast, keyboard-driven interface to find and launch your macOS apps without relying on Spotlight or the default Launchpad.

### Core Features
* **App Indexing**: Instantly scans and indexes `/Applications`, `/System/Applications`, and `~/Applications`.
* **Keyboard Navigation**: Fully usable without a mouse. Type to filter, use the arrow keys to smoothly animate the selection indicator, and hit `Enter` to launch.
* **Live Reloading**: Uses native macOS file system watchers to automatically update the app list if you install or delete software in the background.

⠀

## Screenshots section

<img src="klaunchpad.png" alt="Screenshot" width="600">

⠀

## How to Use (For Users)

1. Make sure you have the **kshell** plugin installed and enabled in `ktools` first, as `klaunchpad` mounts directly into its interface.
2. Download the `klaunchpad` `.zip` archive from the Releases page.
3. Open the **ktools Plugin Manager** from your menu bar and click **import plugins** to install it.
4. Hit `Cmd + Space` to open `kshell` and navigate to the `klaunchpad` tab. 
5. Start typing to filter your applications. Use `Up/Down` arrow keys to navigate the list, and press `Enter` to launch the selected app. 

⠀

by kriaiss.
