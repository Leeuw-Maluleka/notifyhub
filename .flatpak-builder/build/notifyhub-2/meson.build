project('notifyhub', 'c', version: '0.1.0', meson_version: '>= 0.62')

gnome = import('gnome')
python = import('python').find_installation('python3')

app_id = 'org.example.NotifyHub'

# Install Python entry point as a command `notifyhub`
install_data(
  'src/notifyhub.py',
  install_dir: get_option('prefix') / 'libexec' / app_id,
)

configure_file(
  output: 'notifyhub',
  input: 'src/notifyhub.py',
  copy: true,
)

install_script = find_program('install', required: true)
custom_target('install-launcher',
  output: 'installed-launcher',
  command: [install_script, '-D', meson.current_build_dir() / 'notifyhub', get_option('prefix') / 'bin' / 'notifyhub'],
  build_by_default: true,
)

# UI files
install_data('src/ui/main_window.ui', install_dir: get_option('prefix') / 'share' / app_id / 'ui')

# Desktop file
install_data('data/' + app_id + '.desktop', install_dir: get_option('prefix') / 'share' / 'applications')

# AppStream metainfo
install_data('data/' + app_id + '.metainfo.xml', install_dir: get_option('prefix') / 'share' / 'metainfo')

# Icon
install_data('data/icons/hicolor/scalable/apps/' + app_id + '.svg',
  install_dir: get_option('prefix') / 'share' / 'icons' / 'hicolor' / 'scalable' / 'apps')

# GSettings schema
schema_file = 'data/' + app_id + '.gschema.xml'
install_data(schema_file, install_dir: get_option('prefix') / 'share' / 'glib-2.0' / 'schemas')
compiled_schemas = gnome.compile_schemas(build_by_default: true, depend_files: schema_file)
install_data(compiled_schemas, install_dir: get_option('prefix') / 'share' / 'glib-2.0' / 'schemas')

message('NotifyHub configured. Use `meson setup build && meson install -C build`')


