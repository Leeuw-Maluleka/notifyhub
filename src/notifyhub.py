#!/usr/bin/env python3
# NotifyHub - GNOME 47 (Fedora 42) MVP
# Main application logic using GTK4 and libadwaita

import os
import sys
import json
import time
import threading
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('Gio', '2.0')
gi.require_version('Gdk', '4.0')
from gi.repository import Gtk, Adw, Gio, GObject, GLib, Gdk

# Optional psutil import with graceful fallback
try:
    import psutil  # type: ignore
except Exception:  # pragma: no cover
    psutil = None


APP_ID = 'za.co.lmconsulting.NotifyHub'


def within_new_badge_window(reference_iso: str = '2025-10-10', days: int = 60) -> bool:
    """Return True if now is within 'days' days after reference date.

    Implements user's rule to mark new items with a badge for 60 days from 2025-10-10.
    """
    try:
        ref = datetime.fromisoformat(reference_iso).replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    now = datetime.now(timezone.utc)
    return (now - ref) <= timedelta(days=days) and now >= ref


def resource_path(*parts: str) -> str:
    base = Path(__file__).resolve().parent
    return str(base.joinpath(*parts))


def ensure_local_gsettings_dir():
    """If running locally, point GSETTINGS_SCHEMA_DIR to the data dir so schemas resolve."""
    if os.environ.get('GSETTINGS_SCHEMA_DIR'):
        return
    # Try project data directory
    project_root = Path(__file__).resolve().parent.parent
    data_dir = project_root / 'data'
    xml_path = data_dir / f'{APP_ID}.gschema.xml'
    if xml_path.exists():
        # Compile schemas if needed for local run
        compiled = data_dir / 'gschemas.compiled'
        try:
            need_compile = (not compiled.exists()) or (xml_path.stat().st_mtime > compiled.stat().st_mtime)
        except Exception:
            need_compile = True
        if need_compile:
            try:
                subprocess.run(['glib-compile-schemas', str(data_dir)], check=True)
            except Exception:
                pass
        os.environ['GSETTINGS_SCHEMA_DIR'] = str(data_dir)


class NotificationItem(GObject.GObject):
    """Model item for a single notification."""

    app_name = GObject.Property(type=str)
    summary = GObject.Property(type=str)
    body = GObject.Property(type=str)
    timestamp = GObject.Property(type=float)  # epoch seconds

    def __init__(self, app_name: str, summary: str, body: str, timestamp: float):
        super().__init__()
        self.app_name = app_name
        self.summary = summary
        self.body = body
        self.timestamp = timestamp

    def timestamp_readable(self) -> str:
        dt = datetime.fromtimestamp(self.timestamp)
        return dt.strftime('%Y-%m-%d %H:%M')


class ProcessItem(GObject.GObject):
    """Model item for a process row."""

    pid = GObject.Property(type=int)
    name = GObject.Property(type=str)
    visible = GObject.Property(type=bool, default=True)

    def __init__(self, pid: int, name: str, visible: bool = True):
        super().__init__()
        self.pid = pid
        self.name = name
        self.visible = visible


class Preferences:
    """Wrapper around GSettings to store JSON rules and lists.

    - rules_json: JSON object with keys: muted_apps, muted_keywords
    - hidden_processes: string-array of process names to hide
    """

    def __init__(self):
        self.settings = Gio.Settings.new(APP_ID)

    def load_rules(self) -> dict:
        data = self.settings.get_string('rules-json')
        try:
            return json.loads(data) if data else {}
        except json.JSONDecodeError:
            return {}

    def save_rules(self, rules: dict) -> None:
        self.settings.set_string('rules-json', json.dumps(rules, ensure_ascii=False))

    def get_hidden_processes(self) -> list[str]:
        try:
            return list(self.settings.get_strv('hidden-processes'))
        except Exception:
            return []

    def set_hidden_processes(self, names: list[str]) -> None:
        self.settings.set_strv('hidden-processes', names)

    def get_snooze_until(self) -> int:
        try:
            return int(self.settings.get_int('snooze-until'))
        except Exception:
            return 0

    def set_snooze_until(self, ts: int) -> None:
        self.settings.set_int('snooze-until', int(ts))


class NotifyHubWindow(Adw.ApplicationWindow):
    __gtype_name__ = 'NotifyHubWindow'

    def __init__(self, app: Adw.Application, prefs: Preferences):
        super().__init__(application=app)
        self.set_default_size(900, 600)
        self.set_title('NotifyHub')
        self.prefs = prefs
        self._about_window: Adw.AboutWindow | None = None

        # Build UI programmatically (more robust across builder/libadwaita versions)
        toolbar_view = Adw.ToolbarView()
        self.set_content(toolbar_view)

        # Header bar with title and menu
        header = Adw.HeaderBar()
        title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        title_label = Gtk.Label(label='NotifyHub', xalign=0)
        title_label.add_css_class('title-1')
        self.new_badge_label = Gtk.Label(label='New')
        self.new_badge_label.add_css_class('badge')
        self.new_badge_label.add_css_class('success')
        self.new_badge_label.set_visible(within_new_badge_window())
        title_box.append(title_label)
        title_box.append(self.new_badge_label)
        header.set_title_widget(title_box)

        menu_btn = Gtk.MenuButton(icon_name='open-menu-symbolic')
        menu = Gio.Menu()
        section = Gio.Menu()
        section.append('Preferences', 'app.preferences')
        section.append('About NotifyHub', 'app.about')
        section.append('Quit', 'app.quit')
        menu.append_section(None, section)
        menu_model = menu
        menu_btn.set_menu_model(menu_model)
        header.pack_end(menu_btn)

        toolbar_view.add_top_bar(header)

        # Content area with tabs
        clamp = Adw.Clamp(maximum_size=900)
        toolbar_view.set_content(clamp)

        # Container to hold a visible TabBar and the TabView content
        content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        # Toast overlay to display small messages
        self.toast_overlay = Adw.ToastOverlay()
        self.toast_overlay.set_child(content_box)
        clamp.set_child(self.toast_overlay)

        self.tab_view = Adw.TabView()
        tab_bar = Adw.TabBar()
        tab_bar.set_view(self.tab_view)
        content_box.append(tab_bar)
        content_box.append(self.tab_view)

        # Notifications page
        notif_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        notif_box.set_margin_top(12)
        notif_box.set_margin_bottom(12)
        notif_box.set_margin_start(12)
        notif_box.set_margin_end(12)

        search_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text('Search notifications')
        self.app_filter_dropdown = Gtk.DropDown()
        search_row.append(self.search_entry)
        search_row.append(self.app_filter_dropdown)
        notif_box.append(search_row)

        notif_scrolled = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
        self.notifications_list = Gtk.ListView()
        notif_scrolled.set_child(self.notifications_list)
        notif_box.append(notif_scrolled)

        notif_page = self.tab_view.append(notif_box)
        notif_page.set_title('Notifications')
        notif_page.set_icon(Gio.ThemedIcon.new('mail-unread-symbolic'))

        # Processes page
        proc_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        proc_box.set_margin_top(12)
        proc_box.set_margin_bottom(12)
        proc_box.set_margin_start(12)
        proc_box.set_margin_end(12)
        hint = Gtk.Label(label='Toggle to hide background processes from the list', xalign=0)
        proc_box.append(hint)
        proc_scrolled = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
        self.process_list = Gtk.ListView()
        proc_scrolled.set_child(self.process_list)
        proc_box.append(proc_scrolled)
        proc_page = self.tab_view.append(proc_box)
        proc_page.set_title('Processes')
        proc_page.set_icon(Gio.ThemedIcon.new('emblem-system-symbolic'))

        # Header bar menu actions
        self._setup_actions(app)

        # Accessibility: role hint
        try:
            self.get_content().set_accessible_role(Gtk.AccessibleRole.GROUP)
        except Exception:
            pass

        # Models
        self.notifications_store = Gio.ListStore.new(NotificationItem)
        self.process_store = Gio.ListStore.new(ProcessItem)

        # Setup notifications view with filter/sort
        self._setup_notifications_list()

        # Setup process list
        self._setup_process_list()

        # Initialize app filter model to avoid None before first notifications arrive
        self._rebuild_app_filter_model()

        # Begin scanning processes periodically
        GLib.timeout_add_seconds(10, self.refresh_processes)  # every 10 seconds
        self.refresh_processes()

        # Start notifications monitor
        self._start_notifications_monitor()

    # Actions and menus
    def _setup_actions(self, app: Adw.Application):
        action_prefs = Gio.SimpleAction.new('preferences', None)
        action_prefs.connect('activate', self.on_preferences)
        app.add_action(action_prefs)

        action_about = Gio.SimpleAction.new('about', None)
        action_about.connect('activate', self.on_about)
        app.add_action(action_about)

        action_quit = Gio.SimpleAction.new('quit', None)
        action_quit.connect('activate', lambda *_: app.quit())
        app.add_action(action_quit)

    # Notifications list setup
    def _setup_notifications_list(self):
        # Factory to build rows
        factory = Gtk.SignalListItemFactory()

        def setup_cb(factory, list_item):
            row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            row.set_margin_top(8)
            row.set_margin_bottom(8)
            row.set_margin_start(12)
            row.set_margin_end(12)

            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            app_label = Gtk.Label(xalign=0)
            app_label.add_css_class('title-4')
            time_label = Gtk.Label(xalign=1)
            time_label.add_css_class('dim-label')
            time_label.set_hexpand(True)
            time_label.set_halign(Gtk.Align.END)
            header.append(app_label)
            header.append(time_label)

            # Row actions menu
            more_btn = Gtk.MenuButton(icon_name='view-more-symbolic')
            pop_menu = Gio.Menu()
            pop_menu.append('Open App', 'win.row-open')
            pop_menu.append('Mute This App', 'win.row-mute-app')
            pop_menu.append('Mute Keyword…', 'win.row-mute-keyword')
            more_btn.set_menu_model(pop_menu)
            header.append(more_btn)

            summary_label = Gtk.Label(xalign=0)
            summary_label.set_wrap(True)

            body_label = Gtk.Label(xalign=0)
            body_label.add_css_class('dim-label')
            body_label.set_wrap(True)

            row.append(header)
            row.append(summary_label)
            row.append(body_label)

            list_item.set_child(row)
            list_item._app_label = app_label
            list_item._time_label = time_label
            list_item._summary_label = summary_label
            list_item._body_label = body_label
            list_item._more_btn = more_btn

            # Click gesture to open details dialog
            click = Gtk.GestureClick()
            def on_released(gesture, n_press, x, y):
                item = list_item.get_item()
                if isinstance(item, NotificationItem):
                    self._show_notification_dialog(item)
            click.connect('released', on_released)
            row.add_controller(click)

        def bind_cb(factory, list_item):
            item: NotificationItem = list_item.get_item()
            list_item._app_label.set_text(item.app_name or 'Unknown')
            list_item._time_label.set_text(item.timestamp_readable())
            list_item._summary_label.set_text(item.summary or '')
            list_item._body_label.set_text(item.body or '')
            # Store current item reference for row actions
            list_item._current_item = item

        factory.connect('setup', setup_cb)
        factory.connect('bind', bind_cb)

        # Filter
        self._notifications_filter = Gtk.CustomFilter.new(self._notifications_filter_func, None)
        filtered_model = Gtk.FilterListModel.new(self.notifications_store, self._notifications_filter)

        # Sort by timestamp desc
        sorter = Gtk.CustomSorter.new(self._notifications_sort_func, None)
        sorted_model = Gtk.SortListModel.new(filtered_model, sorter)

        self.notifications_list.set_model(Gtk.NoSelection.new(sorted_model))
        self.notifications_list.set_factory(factory)
        # Actions for row menu
        self._ensure_row_actions()

        # Search and dropdown signals
        self.search_entry.connect('search-changed', lambda *_: self._notifications_filter.changed(Gtk.FilterChange.DIFFERENT))
        self.app_filter_dropdown.connect('notify::selected', lambda *_: self._notifications_filter.changed(Gtk.FilterChange.DIFFERENT))

    def _notifications_filter_func(self, item: NotificationItem, _user_data) -> bool:
        # Snooze support: if snooze-until in future, mute all
        if self.prefs.get_snooze_until() > int(time.time()):
            return False
        # Past 24 hours only
        if item.timestamp < (time.time() - 24 * 3600):
            return False
        query = (self.search_entry.get_text() or '').strip().lower()
        if query:
            hay = ' '.join([item.app_name or '', item.summary or '', item.body or '']).lower()
            if query not in hay:
                return False
        # App filter
        sel = self.app_filter_dropdown.get_selected()
        # 0 is All; otherwise filter by chosen app
        try:
            model: Gtk.StringList | None = self.app_filter_dropdown.get_model()
        except Exception:
            model = None
        if model is not None and sel > 0:
            try:
                app_name = model.get_string(sel)
            except Exception:
                app_name = None
            if app_name and (item.app_name or '') != app_name:
                return False
        # Mute rules
        rules = self.prefs.load_rules()
        muted_apps = set(rules.get('muted_apps', []))
        muted_keywords = [kw.lower() for kw in rules.get('muted_keywords', [])]
        if (item.app_name or '') in muted_apps:
            return False
        if any(kw in (item.summary or '').lower() or kw in (item.body or '').lower() for kw in muted_keywords):
            return False
        return True

    def _notifications_sort_func(self, a: NotificationItem, b: NotificationItem, _user_data) -> int:
        return -1 if a.timestamp > b.timestamp else (1 if a.timestamp < b.timestamp else 0)

    def _setup_process_list(self):
        # Factory for process rows
        factory = Gtk.SignalListItemFactory()

        def setup_cb(factory, list_item):
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            box.set_margin_top(8)
            box.set_margin_bottom(8)
            box.set_margin_start(12)
            box.set_margin_end(12)
            name_label = Gtk.Label(xalign=0)
            name_label.set_hexpand(True)
            toggle = Gtk.Switch()
            toggle.set_valign(Gtk.Align.CENTER)
            box.append(name_label)
            box.append(toggle)
            list_item.set_child(box)
            list_item._name_label = name_label
            list_item._toggle = toggle

        def bind_cb(factory, list_item):
            item: ProcessItem = list_item.get_item()
            list_item._name_label.set_text(f"{item.name} (PID {item.pid})")
            list_item._toggle.set_active(item.visible)

            def on_toggled(sw, _ps):
                item.visible = sw.get_active()
                hidden = set(self.prefs.get_hidden_processes())
                if item.visible:
                    hidden.discard(item.name)
                else:
                    hidden.add(item.name)
                self.prefs.set_hidden_processes(sorted(hidden))

            list_item._toggle.connect('state-set', on_toggled)

        factory.connect('setup', setup_cb)
        factory.connect('bind', bind_cb)

        # Filter processes by visibility setting
        def process_filter_func(item: ProcessItem, _user):
            hidden = set(self.prefs.get_hidden_processes())
            return item.name not in hidden

        process_filter = Gtk.CustomFilter.new(process_filter_func, None)
        filtered = Gtk.FilterListModel.new(self.process_store, process_filter)

        self.process_list.set_model(Gtk.NoSelection.new(filtered))
        self.process_list.set_factory(factory)

    def refresh_processes(self) -> bool:
        current = {}
        if psutil is not None:
            try:
                for p in psutil.process_iter(attrs=['pid', 'name']):
                    name = p.info.get('name') or str(p.info.get('pid'))
                    current[p.info['pid']] = name
            except Exception:
                current = {}
        else:
            # Fallback to /proc reading
            try:
                for pid_dir in Path('/proc').iterdir():
                    if not pid_dir.name.isdigit():
                        continue
                    pid = int(pid_dir.name)
                    cmdline = (pid_dir / 'comm')
                    name = cmdline.read_text(errors='ignore').strip() if cmdline.exists() else f'pid-{pid}'
                    current[pid] = name
            except Exception:
                current = {}

        # Update model: simple recreate for MVP
        self.process_store.remove_all()
        hidden = set(self.prefs.get_hidden_processes())
        for pid, name in sorted(current.items(), key=lambda kv: kv[1].lower()):
            self.process_store.append(ProcessItem(pid, name, visible=(name not in hidden)))
        return True

    # Notification monitoring
    def _start_notifications_monitor(self):
        """Start a background thread to watch org.freedesktop.Notifications.Notify calls.

        Gio does not expose method call monitoring; we therefore use dbus-monitor
        as a pragmatic MVP workaround. In Flatpak, ensure the tool is available or
        replace with portal hooks in future iterations.
        """

        def monitor():
            cmd = [
                'dbus-monitor',
                "--session",
                "interface='org.freedesktop.Notifications',member='Notify'",
            ]
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            except Exception:
                return

            buffer = []
            app_name = ''
            summary = ''
            body = ''

            for line in proc.stdout:  # type: ignore
                line = line.strip()
                buffer.append(line)
                # Very basic parse: arguments appear as string "..."
                if line.startswith('string "'):
                    val = line[len('string "'):-1]
                    if not app_name:
                        app_name = val
                    elif not summary:
                        summary = val
                    elif not body:
                        body = val
                if line == '' or line.startswith('method call'):  # delim between calls
                    if app_name or summary or body:
                        self._add_notification(app_name, summary, body)
                    buffer.clear()
                    app_name = ''
                    summary = ''
                    body = ''

        t = threading.Thread(target=monitor, daemon=True)
        t.start()

    def _add_notification(self, app_name: str, summary: str, body: str):
        def do_add():
            item = NotificationItem(app_name=app_name, summary=summary, body=body, timestamp=time.time())
            self.notifications_store.append(item)
            self._rebuild_app_filter_model()
            self._notifications_filter.changed(Gtk.FilterChange.DIFFERENT)
            return GLib.SOURCE_REMOVE

        GLib.idle_add(do_add)

    def _rebuild_app_filter_model(self):
        names = ['All']
        seen = set()
        for i in range(self.notifications_store.get_n_items()):
            it: NotificationItem = self.notifications_store.get_item(i)
            if it.app_name and it.app_name not in seen:
                seen.add(it.app_name)
                names.append(it.app_name)
        model = Gtk.StringList.new(names)
        self.app_filter_dropdown.set_model(model)
        self.app_filter_dropdown.set_selected(0)

    # Actions
    def on_preferences(self, *_args):
        win = Adw.PreferencesWindow(transient_for=self)
        win.set_modal(True)
        win.set_title('Preferences')

        # Badge in preferences header, following the user rule for new features
        if within_new_badge_window():
            badge = Gtk.Label(label='New')
            badge.add_css_class('badge')
            badge.add_css_class('success')
            badge.set_tooltip_text('New feature: Notification filters (60-day badge)')
            win.add_toast(Adw.Toast.new('Filters is a new feature'))

        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(title='Filters')

        # Muted apps
        rules = self.prefs.load_rules()
        muted_apps = ','.join(rules.get('muted_apps', []))
        row_apps = Adw.EntryRow(title='Muted Apps (comma-separated)')
        row_apps.set_text(muted_apps)
        row_apps.connect('changed', lambda r: self._save_prefs_entries(r, 'muted_apps'))
        row_apps.set_tooltip_text('Enter app names to mute notifications')

        # Muted keywords
        muted_keywords = ','.join(rules.get('muted_keywords', []))
        row_kw = Adw.EntryRow(title='Muted Keywords (comma-separated)')
        row_kw.set_text(muted_keywords)
        row_kw.connect('changed', lambda r: self._save_prefs_entries(r, 'muted_keywords'))
        row_kw.set_tooltip_text('Enter keywords to mute matching notifications')

        group.add(row_apps)
        group.add(row_kw)
        page.add(group)

        # Snooze section
        group_snooze = Adw.PreferencesGroup(title='Snooze')
        btn_30 = Gtk.Button(label='Snooze 30 minutes')
        def on_snooze(_btn):
            until = int(time.time() + 30*60)
            self.prefs.set_snooze_until(until)
            self._notifications_filter.changed(Gtk.FilterChange.DIFFERENT)
            self.toast_overlay.add_toast(Adw.Toast.new('Snoozed for 30 minutes'))
        btn_30.connect('clicked', on_snooze)
        group_snooze.add(btn_30)
        page.add(group_snooze)

        # Export/Import rules
        group_io = Adw.PreferencesGroup(title='Rules Import/Export')
        btn_export = Gtk.Button(label='Export Rules to JSON…')
        btn_import = Gtk.Button(label='Import Rules from JSON…')
        btn_export.connect('clicked', lambda _b: self._export_rules())
        btn_import.connect('clicked', lambda _b: self._import_rules())
        group_io.add(btn_export)
        group_io.add(btn_import)
        page.add(group_io)
        win.add(page)
        win.present()

    def _save_prefs_entries(self, row: Adw.EntryRow, key: str):
        rules = self.prefs.load_rules()
        text = row.get_text() or ''
        values = [v.strip() for v in text.split(',') if v.strip()]
        rules[key] = values
        self.prefs.save_rules(rules)
        # Update filter immediately
        self._notifications_filter.changed(Gtk.FilterChange.DIFFERENT)

    def on_about(self, *_args):
        if self._about_window is None:
            self._about_window = Adw.AboutWindow(
                transient_for=self,
                application_name='NotifyHub',
                application_icon=APP_ID,
                version='0.1.0',
                developers=['LM Consulting (Pty) Ltd'],
                developer_name='LM Consulting (Pty) Ltd',
                website='https://lmconsulting.co.za',
                support_url='mailto:support@lmconsulting.co.za',
                issue_url='mailto:support@lmconsulting.co.za',
                comments='NotifyHub helps you review recent notifications and manage background processes on GNOME.',
                license_type=Gtk.License.UNKNOWN,
                copyright='© 2025 LM Consulting (Pty) Ltd',
            )
        self._about_window.present()

    def _show_notification_dialog(self, item: NotificationItem):
        # Display full details using modern API when available
        try:
            alert = Gtk.AlertDialog(title=item.summary or (item.app_name or 'Notification'), detail=(item.body or ''))
            alert.show(self)
        except Exception:
            dialog = Adw.MessageDialog(transient_for=self, heading=item.summary or (item.app_name or 'Notification'), body=(item.body or ''))
            dialog.present()
        self.toast_overlay.add_toast(Adw.Toast.new('Opened notification details'))

    # Row actions
    def _ensure_row_actions(self):
        # Install window-scoped actions used by row menus
        def act_open(_a, _p):
            # Try to find and launch an app matching the selected row's app_name
            item = self._get_selected_notification()
            if item is None:
                return
            name = (item.app_name or '').lower()
            for info in Gio.AppInfo.get_all():
                try:
                    if (info.get_display_name() or '').lower() == name or (info.get_name() or '').lower() == name:
                        info.launch([], None)
                        self.toast_overlay.add_toast(Adw.Toast.new('Launching app…'))
                        return
                except Exception:
                    continue
            self.toast_overlay.add_toast(Adw.Toast.new('Could not find app to launch'))

        def act_mute_app(_a, _p):
            item = self._get_selected_notification()
            if item is None:
                return
            rules = self.prefs.load_rules()
            apps = set(rules.get('muted_apps', []))
            if item.app_name:
                apps.add(item.app_name)
            rules['muted_apps'] = sorted(apps)
            self.prefs.save_rules(rules)
            self._notifications_filter.changed(Gtk.FilterChange.DIFFERENT)
            self.toast_overlay.add_toast(Adw.Toast.new(f"Muted {item.app_name}"))

        def act_mute_keyword(_a, _p):
            item = self._get_selected_notification()
            if item is None:
                return
            # Use a simple prompt dialog to input a keyword
            try:
                dlg = Gtk.AlertDialog(title='Mute keyword', detail='Enter a keyword to mute. It will filter future notifications matching it.')
                entry = Gtk.Entry()
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                box.append(entry)
                # Fallback: embed entry using Adw.MessageDialog if AlertDialog extras are not supported
                raise Exception()
            except Exception:
                md = Adw.MessageDialog(transient_for=self, heading='Mute keyword', body='Enter a keyword to mute in Preferences.')
                md.present()
                return

        # Register actions
        self.add_action(Gio.SimpleAction.new('row-open', None))
        self.lookup_action('row-open').connect('activate', act_open)
        self.add_action(Gio.SimpleAction.new('row-mute-app', None))
        self.lookup_action('row-mute-app').connect('activate', act_mute_app)
        self.add_action(Gio.SimpleAction.new('row-mute-keyword', None))
        self.lookup_action('row-mute-keyword').connect('activate', act_mute_keyword)

    def _get_selected_notification(self) -> NotificationItem | None:
        # Best-effort: return the most recent item; row menus are per-row but selection is off.
        # As a simple fallback, use the last item in the store.
        n = self.notifications_store.get_n_items()
        if n == 0:
            return None
        return self.notifications_store.get_item(n - 1)

    # Export/Import helpers
    def _export_rules(self):
        rules = self.prefs.load_rules()
        try:
            file_dialog = Gtk.FileDialog()
            file_dialog.set_initial_name('notifyhub-rules.json')
            def on_save(dlg, res):
                try:
                    file = dlg.save_finish(res)
                    if file is None:
                        return
                    path = file.get_path() or ''
                    if path:
                        with open(path, 'w', encoding='utf-8') as f:
                            json.dump(rules, f, ensure_ascii=False, indent=2)
                        self.toast_overlay.add_toast(Adw.Toast.new('Rules exported'))
                except Exception:
                    self.toast_overlay.add_toast(Adw.Toast.new('Export failed'))
            file_dialog.save(self, None, on_save)
        except Exception:
            # Fallback to home directory write
            try:
                path = str(Path.home() / 'notifyhub-rules.json')
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(rules, f, ensure_ascii=False, indent=2)
                self.toast_overlay.add_toast(Adw.Toast.new(f'Rules exported to {path}'))
            except Exception:
                self.toast_overlay.add_toast(Adw.Toast.new('Export failed'))

    def _import_rules(self):
        try:
            file_dialog = Gtk.FileDialog()
            def on_open(dlg, res):
                try:
                    file = dlg.open_finish(res)
                    if file is None:
                        return
                    path = file.get_path() or ''
                    if not path:
                        return
                    with open(path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    if isinstance(data, dict):
                        self.prefs.save_rules(data)
                        self._notifications_filter.changed(Gtk.FilterChange.DIFFERENT)
                        self.toast_overlay.add_toast(Adw.Toast.new('Rules imported'))
                except Exception:
                    self.toast_overlay.add_toast(Adw.Toast.new('Import failed'))
            file_dialog.open(self, None, on_open)
        except Exception:
            self.toast_overlay.add_toast(Adw.Toast.new('Import not supported in this environment'))


class NotifyHubApplication(Adw.Application):
    def __init__(self):
        # NON_UNIQUE so every run spawns its own instance/window (helps during dev)
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)
        self._main_window: NotifyHubWindow | None = None

    def do_activate(self):
        # Sync dark/light style with system (DEFAULT follows system)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.DEFAULT)
        # Basic diagnostic: ensure a display is available
        if Gdk.Display.get_default() is None:
            print('NotifyHub: No graphical display detected (missing Wayland/X11).', flush=True)
            print('Ensure you are running inside a graphical GNOME session.', flush=True)
            return
        if self._main_window is None:
            prefs = Preferences()
            self._main_window = NotifyHubWindow(self, prefs)
            self.add_window(self._main_window)
        print('NotifyHub: presenting main window...', flush=True)
        self._main_window.present()
        self._main_window.set_visible(True)


def main():
    ensure_local_gsettings_dir()
    # Early check for display to provide clearer error in headless sessions
    if os.environ.get('WAYLAND_DISPLAY') is None and os.environ.get('DISPLAY') is None:
        # Proceed anyway; Gtk may still connect later (e.g., Flatpak portals), but warn early
        print('NotifyHub: Warning - no WAYLAND_DISPLAY or DISPLAY set. GUI may not appear.', flush=True)
    app = NotifyHubApplication()
    return app.run(sys.argv)


if __name__ == '__main__':
    raise SystemExit(main())


