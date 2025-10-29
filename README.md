# NotifyHub

A modern GNOME application for managing system notifications and background processes, built with GTK4 and libadwaita.

![NotifyHub Screenshot](screenshot.png)

## Features

- **Notification Dashboard**: View and search recent notifications (past 24 hours)
- **Background Process Manager**: Toggle visibility of running processes
- **Smart Filtering**: Mute notifications by app or keyword
- **Snooze Support**: One-click quiet hours (30 minutes)
- **Export/Import**: Save and share your filter rules
- **Modern UI**: Adaptive design following GNOME Human Interface Guidelines
- **Accessibility**: Full screen reader support

## Installation

### From Flathub (Recommended)
```bash
flatpak install flathub org.example.NotifyHub
```

### From Source
```bash
git clone https://github.com/Leeuw-Maluleka/notifyhub.git
cd notifyhub
python3 src/notifyhub.py
```

### Build Flatpak
```bash
flatpak-builder --user --install --force-clean build-dir org.example.NotifyHub.json
flatpak run org.example.NotifyHub
```

## Usage

1. **View Notifications**: Switch to the Notifications tab to see recent system notifications
2. **Search**: Use the search bar to find specific notifications
3. **Filter by App**: Use the dropdown to filter notifications by application
4. **Manage Processes**: Switch to the Processes tab to hide/show background processes
5. **Set Rules**: Go to Preferences to add mute rules for apps or keywords
6. **Snooze**: Use the 30-minute snooze button for quiet hours

## Requirements

- GNOME 47+ (Fedora 42, Ubuntu 24.10+, etc.)
- Python 3.12+
- GTK4 and libadwaita

## Development

### Project Structure
- `src/notifyhub.py`: Main application logic
- `src/ui/main_window.ui`: GTK Builder UI definition
- `data/`: Desktop files, schemas, and icons
- `meson.build`: Build configuration
- `org.example.NotifyHub.json`: Flatpak manifest

### Building
```bash
meson setup build
meson install -C build
```

## About

Developed by [LM Consulting (Pty) Ltd](https://lmconsulting.co.za)

- **Website**: https://lmconsulting.co.za
- **Support**: support@lmconsulting.co.za
- **License**: MIT

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Roadmap

- [ ] Replace dbus-monitor with proper D-Bus monitoring
- [ ] Add more snooze duration options
- [ ] Per-app advanced settings
- [ ] Notification history beyond 24 hours
- [ ] Dark/light theme preferences