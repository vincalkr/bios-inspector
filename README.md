<img src="assets/bios-inspector-128.png" align="right" width="96" alt="">

# BIOS Inspector

**English** · [Italiano](README.it.md)

A Linux desktop app (GTK 4 + libadwaita) that reads **every UEFI BIOS setup option**, including the ones the manufacturer hides. You can browse them the way the real BIOS menu shows them, with the current value next to each one. It can also save snapshots of your configuration, so after a BIOS reset you can see exactly what changed.

**Read-only:** it never writes to the firmware or to the EFI variables.

![BIOS view](docs/bios-en.png)

| | |
|---|---|
| ![List](docs/list-en.png) | ![Snapshots](docs/snaps-en.png) |

---

## Features

- **BIOS view**: a navigator that rebuilds the real setup UI. It has the same tabs, submenus, section titles and item order, plus breadcrumbs and a help panel. Hidden menus (`SuppressIf`) can be shown on request.
- **List**: every option in a sortable, searchable table. You can filter by *changed from default*, *conditional/hidden*, *with value* and *this CPU only*. **Show in BIOS** jumps straight to the menu page that contains an option.
- **Snapshots**: save the whole configuration (readable values plus a raw copy of the EFI variables) and compare a snapshot with the current state or with another snapshot.
  - Each difference shows where it lives in the menu.
  - Values that went back to default are flagged.
  - An automatic snapshot is taken whenever the configuration changes, and the app warns you after a reset.
- **Any manufacturer**: the BIOS file can be a vendor zip/exe, an ASUS `.CAP` capsule, a `.ROM`/`.BIN` image, an extracted folder, or a direct flash read with `flashrom`. MSI boards also get an automatic download of the installed version. For other brands, the app opens a search for the vendor's support page.
- **CPU-aware**: AMD BIOSes contain menus for several CPU families (Raphael, Phoenix, Strix…). The app detects your CPU and hides the menus that don't apply to it.
- **Multilingual**: Italian and English. The app follows the system language and can be switched from the menu. Adding a language only takes a JSON file.
- **Built-in guide**: about fifty key settings (virtualization, Above 4G/Re-Size BAR, CSM/Secure Boot/TPM, EXPO/XMP, Memory Context Restore, FCLK/UCLK, SoC/VDDIO voltages, PBO, Curve Optimizer, C-states, ASPM, ErP…) come with a plain-language explanation. Each one also shows the risk level, recommended values for general use, gaming, virtualization/Linux and power saving, a ✓ when your current value matches, and related options. Options are matched by name, so the guide also works on other vendors' BIOSes (434 options covered on the test board).
- Command-line interface and static **HTML report** export.

Tested on an MSI MAG X670E TOMAHAWK WIFI (AMI Aptio BIOS 1.L1) with a Ryzen 9 9900X. The app found **5,502 options**, 4,542 of them with a value it could read.

## How it works

UEFI setup menus are described by standard structures called **IFR** (*Internal Forms Representation*), stored inside the firmware modules. Each item declares its prompt, help text, allowed values, default, visibility conditions and, most importantly, the **EFI variable and byte offset** that holds its value. It also declares how pages link to each other.

```
 BIOS file (zip/exe/.CAP/.ROM) or flash dump
        │  UEFIExtract       → unpacks every firmware module
        ▼
 PE32 modules (Setup, AMD CBS, AOD, PBS, …)
        │  IFRExtractor-RS   → decodes the menus
        ▼
 data/ifr/*.ifr.txt ─────────┐
                             │  bios_inspector
 /sys/firmware/efi/efivars ──┘  (variable + offset → current value,
                             │   FormSet/Form/Ref → menu tree)
                             ▼
             BIOS view · List · Snapshots · HTML report
```

When IFRExtractor produces several form-package × string-package combinations, the app picks the matching one automatically by scoring how consistent the strings are.

## Requirements

- Linux booted in **UEFI** mode (`/sys/firmware/efi` exists)
The AppImage only needs a reasonably recent x86-64 Linux distribution. To run from source you need:

- Python ≥ 3.10
- GUI: GTK ≥ 4.10, libadwaita ≥ 1.5, PyGObject. They are preinstalled on recent GNOME desktops. On Debian/Ubuntu you can install them with:
  ```bash
  sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
  ```
- Optional: `7z` (unpacks vendor `.exe` files), `flashrom` (direct flash read)

`sudo` is not needed for normal use: setup variables are readable by a normal user.

### Administrator access

Some operations need root: reading the flash chip with `flashrom`, and on some distributions reading setup variables that are not world-readable. In those cases the app asks for the password with the desktop's own dialog through **polkit** (`pkexec`). It never asks you to type the password into the app.

| Desktop | Who shows the dialog |
|---|---|
| GNOME | GNOME Shell (built in) |
| KDE Plasma | `polkit-kde-agent-1` |
| Cinnamon, MATE, Budgie | built in / `mate-polkit` / `budgie-polkit` |
| XFCE | `xfce-polkit` or `polkit-gnome` |
| LXQt | `lxqt-policykit` |
| Sway, Hyprland, other WMs | an agent you start yourself (`polkit-gnome`, `hyprpolkitagent`, `lxqt-policykit`…) |

If `pkexec` finds no agent, the app tries the desktop's alternatives (`kdesu`, `lxqt-sudo`) and `run0` from systemd. If none works, it explains which agent to install. From the command line it uses `sudo`. Only system commands (`flashrom`, `base64`) run as root, never the app's own code.

When some setup variables can't be read, a banner shows how many are affected and offers an **Authorize…** button. Values read this way are kept in memory for the session only. While variables are missing, the app doesn't take automatic snapshots, so it never saves an incomplete one.

When running from source, on first use the app downloads [UEFIExtract](https://github.com/LongSoft/UEFITool) and [IFRExtractor-RS](https://github.com/LongSoft/IFRExtractor-RS) into `data/tools/`.

## Download (no installation)

Download **`BIOS-Inspector-<version>-x86_64.AppImage`** from the [Releases](https://github.com/vincalkr/bios-inspector/releases) page. It is a single executable file that contains everything it needs: Python, GTK 4, libadwaita, UEFIExtract, IFRExtractor and the icon.

```bash
chmod +x BIOS-Inspector-*-x86_64.AppImage
./BIOS-Inspector-*-x86_64.AppImage              # app
./BIOS-Inspector-*-x86_64.AppImage --cli --info # command line
```

You can also just double-click it in your file manager. To add it to the application menu with its icon, run `./install.sh BIOS-Inspector-*-x86_64.AppImage` from a clone of the repository. The AppImage keeps its data in `~/.local/share/bios-inspector`.

## Running from source

```bash
git clone https://github.com/vincalkr/bios-inspector.git
cd bios-inspector
./bios-inspector          # opens the app
./install.sh              # optional: adds it to the application menu with its icon
```

On first launch, give the app the BIOS that is installed on your machine. Use one of the **Import BIOS…**, **Download from manufacturer…** or **Read from flash…** buttons.

> **Important:** extract the *exact* BIOS version that is installed. With a different version the offsets may not match and the values will be wrong. After a BIOS update, import the new version again.

### Keyboard shortcuts

| Key | Action |
|---|---|
| `Alt+1` / `Alt+2` / `Alt+3` | BIOS view / List / Snapshots |
| `Ctrl+F` | Search |
| `Ctrl+R` | Reload current values |
| `Ctrl+O` | Import BIOS |
| `Ctrl+S` | Save snapshot |
| `Esc` / `Backspace` | Back (BIOS view) |

## Command line

```bash
./bios-inspector --cli --info                     # hardware, vendor, CPU menu variant
./bios-inspector --cli --explain EXPO             # built-in guide for an option
./bios-inspector --cli --bios ~/Downloads/7E12v1L2.zip
./bios-inspector --cli --download                 # MSI: installed version
./bios-inspector --cli --flash                    # flashrom (sudo)
./bios-inspector --cli                            # HTML report → report.html

./bios-inspector --cli --snapshot "stable OC"     # save a snapshot
./bios-inspector --cli --snapshots                # list snapshots
./bios-inspector --cli --compare                  # last snapshot vs current
./bios-inspector --cli --compare A.json [B.json]  # A vs current, or A vs B
```

Sample output after a BIOS reset:

```
~ Overclocking › EXPO: Profile 1 -> Disabled  (default)
~ Advanced › AMD CBS › CPU Common Options › Global C-state Control: Disabled -> Auto  (default)
```

## Vendor support

| BIOS / vendor | Status |
|---|---|
| AMI Aptio (MSI, ASUS, Gigabyte, ASRock…) | ✅ fully supported |
| MSI | ✅ plus automatic download of the installed version |
| ASUS `.CAP` capsules | ✅ |
| Insyde / Phoenix (many laptops) | ⚠️ menus are extracted, some variables may be named differently |
| Dell / HP / Lenovo packages | ⚠️ some are encrypted. Unpack them with the vendor tool or use *Read from flash* |
| Legacy BIOS, Macs, virtual machines | ❌ |

## Project layout

```
bios-inspector/
├── bios-inspector          launcher from source (GUI, or CLI with --cli)
├── install.sh              adds the app (source or AppImage) to the application menu
├── pyproject.toml
├── assets/                 app icon (SVG + PNG)
├── docs/                   screenshots
├── packaging/              AppImage build: build.sh, PyInstaller spec, .desktop, metainfo
├── src/
│   ├── main.py             entry point (GUI, or CLI with --cli)
│   ├── firmware.py         unpacking, firmware image detection, UEFIExtract/IFRExtractor, flashrom
│   ├── ifr.py              IFR parser: options and menu structure
│   ├── menu.py             menu tree: tabs, pages, links, paths, "show in BIOS"
│   ├── efivars.py          EFI variable reader
│   ├── privileged.py       root access through polkit/pkexec (or sudo)
│   ├── model.py            joins IFR and current values
│   ├── snapshot.py         snapshots and comparison
│   ├── knowledge.py, guides/  built-in option guide (it/en)
│   ├── system.py           DMI, CPU, AMD menu variant
│   ├── vendors.py          vendor detection, download, support pages
│   ├── report.py           HTML export
│   ├── cli.py              command line
│   ├── version.py          version and author
│   ├── i18n.py, locales/   translations
│   ├── templates/, icons/  HTML report template, app icon
│   └── gui/                GTK 4 / libadwaita app (window, BIOS view, list, snapshots)
└── data/                   local, not versioned: ifr/, tools/, work/, snapshots/, settings.json
```

With the AppImage or `pip install .`, data goes to `~/.local/share/bios-inspector`. You can override the location with `BIOS_INSPECTOR_DATA`.

## Building the AppImage

```bash
packaging/build.sh        # → dist/BIOS-Inspector-<version>-x86_64.AppImage
```

The script uses the GTK 4 / libadwaita / PyGObject installed on the build machine and copies them into the bundle. It downloads PyInstaller, appimagetool, UEFIExtract and IFRExtractor into `build/`, and installs nothing on the system. The AppImage runs on distributions with the same or a newer glibc than the build machine.

## Translations

UI strings are written in Italian in the code and wrapped in `_()`. To add a language, copy `src/locales/en.json` to `<code>.json` (for example `de.json`) and translate the values. The language then shows up automatically in the *Language* menu. You can force a language with `BIOS_INSPECTOR_LANG=en`.

## Limitations and safety

- Read-only by design. Changing hidden options (for example with a modified GRUB `setup_var`) is possible, but a wrong value can leave the machine unable to boot. This tool deliberately does not do it.
- Visibility conditions (`SuppressIf`/`GrayOutIf`) are shown but not evaluated.
- Some vendors' menus add copies of the same option for different CPU families. Every copy is shown.
- The `data/` folder holds the vendor's firmware and is never committed.

## Author

**Vincenzo Calendini** · [github.com/vincalkr](https://github.com/vincalkr)

## License

[MIT](LICENSE). UEFIExtract and IFRExtractor-RS (© Nikolaj Schlej, LongSoft) are third-party tools under their own BSD licenses. The source version downloads them at runtime. The AppImage includes them together with their license files. BIOS Inspector is not affiliated with MSI, AMI, AMD or any other manufacturer.
