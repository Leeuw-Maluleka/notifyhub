# NotifyHub (GNOME 47 / Fedora 42)

NotifyHub is a GNOME/libadwaita application to manage system notifications and background processes.
It targets GNOME 47 and is packaged for Flatpak.

## Project Structure

- `src/notifyhub.py`: Main Python application (Adw.Application, D-Bus, psutil)
- `src/ui/main_window.ui`: GTK Builder UI
- `data/org.example.NotifyHub.desktop`: Desktop launcher entry
- `data/org.example.NotifyHub.gschema.xml`: GSettings schema
- `data/icons/hicolor/scalable/apps/org.example.NotifyHub.svg`: Icon
- `meson.build`: Build configuration
- `org.example.NotifyHub.json`: Flatpak manifest

## Requirements

- Python 3.12+, PyGObject (GTK4), libadwaita, dbus-tools
- Optional: `pip install --user psutil schedule`

## Run Locally

```bash
python3 src/notifyhub.py
```

Notes:
- Sets `GSETTINGS_SCHEMA_DIR` to `data/` when running from source.
- Uses `dbus-monitor` to observe `org.freedesktop.Notifications.Notify` calls (MVP workaround).

## Build and Install with Meson

```bash
meson setup build
meson install -C build
```

If needed:
```bash
sudo glib-compile-schemas /usr/share/glib-2.0/schemas
```

Run: `notifyhub`

## Flatpak Build

```bash
flatpak-builder --user --install --force-clean build-dir org.example.NotifyHub.json
flatpak run org.example.NotifyHub
```

## How It Works

- Notifications: background thread parses `dbus-monitor` output
- Processes: `psutil` (fallback `/proc`) with visibility toggles
- Filters: JSON stored in GSettings `rules-json`

## New Features

- Row actions: open app, mute app, mute keyword (menu at end of each row)
- Snooze: one-click 30-minute quiet hours (Preferences → Snooze)
- Import/Export: save or load rules as JSON (Preferences)
- About window: LM Consulting (Pty) Ltd details

## Future Improvements

- Replace `dbus-monitor` with proper D-Bus or portal approach
- Snooze via `schedule`, per-app advanced controls
