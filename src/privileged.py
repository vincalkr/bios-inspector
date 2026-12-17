"""Esecuzione di comandi come amministratore, nel modo nativo del desktop.

Su Linux l'interfaccia standard è polkit: `pkexec` chiede la password attraverso
l'"agente polkit" del desktop in uso, quindi il dialogo ha lo stile del sistema:

  GNOME            integrato in gnome-shell
  KDE Plasma       polkit-kde-agent-1
  Cinnamon / MATE  integrato / mate-polkit
  XFCE             xfce-polkit o polkit-gnome
  LXQt             lxqt-policykit
  Budgie           budgie-polkit
  Sway, Hyprland…  da avviare a mano (polkit-gnome, hyprpolkitagent, lxqt-policykit…)

Se pkexec non trova un agente si provano le alternative del desktop (kdesu, lxqt-sudo)
e run0 di systemd (che usa anch'esso polkit). Da terminale si usa sudo.
Si eseguono solo comandi di sistema (flashrom, base64): mai codice dell'app come root.
"""
import os, shutil, subprocess

from i18n import _


class AuthCancelled(RuntimeError):
    """L'utente ha annullato o negato l'autorizzazione."""


class NoAuthAgent(RuntimeError):
    """Nessun metodo grafico di autorizzazione disponibile."""


def desktop():
    return (os.environ.get('XDG_CURRENT_DESKTOP') or os.environ.get('DESKTOP_SESSION') or '').lower()


def _clean_env():
    """Ambiente senza le variabili dell'AppImage/PyInstaller, che confonderebbero i programmi di sistema."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('APPIMAGE', 'APPDIR', 'ARGV0', 'OWD', '_PYI', 'PYTHON', 'GI_', 'GTK_', 'GDK_PIXBUF', 'XDG_DATA_DIRS'))}
    for k in ('LD_LIBRARY_PATH', 'LD_PRELOAD'):
        orig = os.environ.get(k + '_ORIG')
        if orig is not None: env[k] = orig
        else: env.pop(k, None)
    env['PATH'] = '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'
    return env


def methods(gui=True):
    """Metodi disponibili, in ordine di preferenza per il desktop corrente."""
    de = desktop()
    order = ['pkexec']
    if 'kde' in de or 'plasma' in de: order += ['kdesu', 'kdesudo']
    if 'lxqt' in de: order += ['lxqt-sudo']
    order += ['run0']
    if not gui: order = ['sudo'] + order
    return [m for m in order if shutil.which(m) or os.path.exists(f'/usr/lib/x86_64-linux-gnu/libexec/{m}')]


def _wrap(method, argv):
    if method == 'pkexec': return ['pkexec', '--disable-internal-agent', *argv]
    if method in ('kdesu', 'kdesudo'): return [shutil.which(method), '-t', '-c', ' '.join(_q(a) for a in argv)]
    if method == 'lxqt-sudo': return ['lxqt-sudo', *argv]
    if method == 'run0': return ['run0', *argv]
    if method == 'sudo': return ['sudo', *argv]
    raise ValueError(method)


def _q(s):
    return "'" + s.replace("'", "'\\''") + "'"


def run(argv, gui=True, input=None):
    """Esegue argv come root e restituisce stdout (bytes).
    Solleva AuthCancelled se l'utente annulla, NoAuthAgent se non c'è modo di chiedere la password."""
    if os.geteuid() == 0:
        return subprocess.run(argv, check=True, capture_output=True, input=input).stdout
    tried = []
    for m in methods(gui):
        cmd = _wrap(m, argv)
        r = subprocess.run(cmd, capture_output=True, input=input, env=_clean_env(),
                           stdin=None if input is not None else subprocess.DEVNULL)
        if r.returncode == 0:
            return r.stdout
        err = (r.stderr or b'').decode(errors='replace')
        tried.append(f'{m}: {err.strip().splitlines()[-1] if err.strip() else r.returncode}')
        if m == 'pkexec':
            if r.returncode == 126:                       # annullato / non autorizzato
                raise AuthCancelled(_('Autorizzazione annullata'))
            if 'agent' in err.lower() or 'textual authentication' in err.lower() or r.returncode == 127:
                continue                                  # nessun agente polkit: prova il prossimo metodo
        if m in ('kdesu', 'kdesudo', 'lxqt-sudo') and r.returncode in (1, 255) and not err.strip():
            raise AuthCancelled(_('Autorizzazione annullata'))
        if r.returncode not in (126, 127):               # il comando è partito ma ha fallito
            raise RuntimeError(err.strip() or f'exit {r.returncode}')
    raise NoAuthAgent(no_agent_help() + ('\n\n' + '\n'.join(tried) if tried else ''))


def no_agent_help():
    de = desktop()
    hint = {
        'kde': 'polkit-kde-agent-1', 'plasma': 'polkit-kde-agent-1', 'xfce': 'xfce-polkit / polkit-gnome',
        'lxqt': 'lxqt-policykit', 'mate': 'mate-polkit', 'budgie': 'budgie-polkit',
        'sway': 'polkit-gnome / lxqt-policykit', 'hyprland': 'hyprpolkitagent',
    }
    agent = next((v for k, v in hint.items() if k in de), 'polkit-gnome / lxqt-policykit')
    return _('Nessun agente di autenticazione (polkit) attivo per chiedere la password di amministratore. '
             'Installa e avvia un agente per il tuo desktop (es. {a}) oppure usa la riga di comando con sudo.').format(a=agent)


# ---- operazioni concrete ---------------------------------------------------------------

def read_files(paths, gui=True):
    """Legge file leggibili solo da root (es. alcune variabili EFI). Restituisce {percorso: bytes}.
    Una sola richiesta di autorizzazione per tutti i file."""
    import base64
    if not paths: return {}
    b64 = shutil.which('base64') or '/usr/bin/base64'
    out = run(['/bin/sh', '-c', 'for f; do printf "%s\\n" "$f"; ' + b64 + ' -w0 "$f" 2>/dev/null; echo; done', 'sh', *paths], gui=gui)
    lines = out.decode().split('\n')
    res = {}
    for name, data in zip(lines[0::2], lines[1::2]):
        if name and data: res[name] = base64.b64decode(data)
    return res


# ---- installazione di pacchetti -----------------------------------------------------------

def install_command(package):
    """Comando non interattivo per installare un pacchetto con il gestore del sistema, o None.
    PackageKit (pkcon) è il più generico e si integra con polkit; altrimenti il gestore nativo."""
    if shutil.which('pkcon'): return ['pkcon', '-y', 'install', package]
    for exe, cmd in (('apt-get', ['apt-get', 'install', '-y', package]),
                     ('dnf', ['dnf', 'install', '-y', package]),
                     ('zypper', ['zypper', '--non-interactive', 'install', package]),
                     ('pacman', ['pacman', '-S', '--noconfirm', '--needed', package]),
                     ('apk', ['apk', 'add', package]),
                     ('xbps-install', ['xbps-install', '-y', package]),
                     ('emerge', None)):
        if shutil.which(exe): return cmd
    return None


def install_package(package, gui=True):
    cmd = install_command(package)
    if not cmd: raise RuntimeError(_('Gestore pacchetti non riconosciuto'))
    if cmd[0] == 'pkcon':          # PackageKit chiede da solo l'autorizzazione via polkit
        r = subprocess.run(cmd, capture_output=True, env=_clean_env())
        if r.returncode != 0:
            out = (r.stderr or r.stdout or b'').decode(errors='replace').strip().splitlines()
            raise RuntimeError(out[-1] if out else 'pkcon')
        return True
    exe = shutil.which(cmd[0]); cmd = [exe] + cmd[1:]
    if cmd[0].endswith('apt-get'):
        cmd = ['/usr/bin/env', 'DEBIAN_FRONTEND=noninteractive'] + cmd
    run(cmd, gui=gui)
    return True
