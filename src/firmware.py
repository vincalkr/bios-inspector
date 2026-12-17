"""Estrazione del firmware: dal file del produttore ai menu IFR decodificati."""
import glob, os, re, shutil, subprocess, zipfile

from paths import BUNDLED_TOOLS_DIR, IFR_DIR, TOOLS_DIR, WORK_DIR
from i18n import _
from util import fetch, log

TOOLS = {
    'uefiextract': 'https://github.com/LongSoft/UEFITool/releases/download/A78/UEFIExtract_NE_A78_x64_linux.zip',
    'ifrextractor': 'https://github.com/LongSoft/IFRExtractor-RS/releases/download/v1.6.1/ifrextractor_1.6.1_linux.zip',
}


def ensure_tools():
    if all(os.path.exists(os.path.join(BUNDLED_TOOLS_DIR, n)) for n in TOOLS):   # binario: strumenti inclusi
        return {n: os.path.join(BUNDLED_TOOLS_DIR, n) for n in TOOLS}
    tdir = TOOLS_DIR; os.makedirs(tdir, exist_ok=True)
    for name, url in TOOLS.items():
        exe = os.path.join(tdir, name)
        if not os.path.exists(exe):
            z = os.path.join(tdir, name + '.zip'); fetch(url, z)
            with zipfile.ZipFile(z) as zf:
                member = next(m for m in zf.namelist() if os.path.basename(m).lower() == name)
                with zf.open(member) as s, open(exe, 'wb') as d: shutil.copyfileobj(s, d)
            os.chmod(exe, 0o755); os.remove(z)
    return {n: os.path.join(tdir, n) for n in TOOLS}


ARCHIVE_EXT = ('.zip', '.7z', '.rar', '.cab', '.exe', '.tar', '.gz', '.xz', '.bz2', '.msi')


def unpack(path, out, depth=0):
    """Scompatta ricorsivamente zip/7z/exe/cab (gli eseguibili dei produttori spesso sono archivi)."""
    os.makedirs(out, exist_ok=True)
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf: zf.extractall(out)
    elif shutil.which('7z'):
        r = subprocess.run(['7z', 'x', '-y', f'-o{out}', path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode != 0: return
    else:
        return
    if depth < 3:
        for root, _dirs, fs in os.walk(out):
            for f in fs:
                p = os.path.join(root, f)
                if f.lower().endswith(ARCHIVE_EXT):
                    unpack(p, p + '.d', depth + 1)


def fw_score(path):
    """Punteggio di quanto un file sembra un'immagine firmware UEFI (0 = no)."""
    size = os.path.getsize(path)
    if size < 1 << 20: return 0
    with open(path, 'rb') as f: data = f.read()
    fvh = data.count(b'_FVH')            # firmware volume header
    if not fvh: return 0
    score = fvh * 10 + size // (1 << 20)
    if data[:4] == b'\x5a\xa5\xf0\x0f' or b'\x5a\xa5\xf0\x0f' in data[:0x20]: score += 50  # Intel flash descriptor
    if data[:16] in CAPSULE_GUIDS: score += 30
    return score


CAPSULE_GUIDS = {  # EFI / AMI Aptio / ASUS capsule
    bytes.fromhex('BD86663B760D3040B70EB5519E2FC5A0'), bytes.fromhex('8BA63C4A2377FB48803D578CC1FEC44D'),
    bytes.fromhex('90BBEE14A3EB4C7FBD3C3A73E3F7A24F'), bytes.fromhex('B9829CAC0E6CC74BAB2A2D9C8D4A1A2B'),
}


def find_rom(path):
    """Accetta zip/exe/cab del produttore, una cartella, una capsula (.CAP) o un'immagine
    (.ROM/.BIN/.Fxx…) e restituisce il file che contiene il firmware UEFI."""
    if os.path.isfile(path) and fw_score(path) and not zipfile.is_zipfile(path):
        return path
    if os.path.isfile(path):
        out = os.path.join(WORK_DIR, 'unpacked'); shutil.rmtree(out, ignore_errors=True)
        unpack(path, out); path = out
    cands = [os.path.join(r, f) for r, _dirs, fs in os.walk(path) for f in fs]
    scored = sorted(((fw_score(c), c) for c in cands), reverse=True)
    if not scored or scored[0][0] == 0:
        raise RuntimeError(_('Nessuna immagine firmware UEFI trovata nel file. Se è un aggiornamento cifrato '
                             '(alcuni Dell/HP/Lenovo), prova "Leggi dalla flash" oppure estrai prima il pacchetto '
                             'con lo strumento del produttore.'))
    return scored[0][1]


class FlashError(RuntimeError):
    """Lettura della flash non riuscita; `kind` dice perché (crash, unsupported, locked, notfound, other)."""
    def __init__(self, kind, detail):
        self.kind, self.detail = kind, detail
        super().__init__(flash_error_text(kind, detail))


def flash_error_text(kind, detail=''):
    msg = {
        'crash': _('flashrom si è chiuso in modo anomalo su questa scheda: il controller della flash '
                   '(frequente sulle schede AMD recenti, es. AM5) non è supportato dalla versione installata.'),
        'unsupported': _('flashrom non supporta il chipset o il controller della flash di questa scheda.'),
        'locked': _('La flash è protetta in lettura dal firmware o dal chipset.'),
        'notfound': _('flashrom non ha trovato il chip della flash.'),
    }.get(kind, _('flashrom non è riuscito a leggere la flash.'))
    return msg + (f'\n\n{detail}' if detail else '')


def _classify_flash_error(text):
    t = text.lower()
    if 'segmentation fault' in t or 'core dumped' in t or 'illegal instruction' in t: return 'crash'
    if 'not supported' in t or 'unsupported' in t or 'unknown chipset' in t or 'no supported' in t: return 'unsupported'
    if 'locked' in t or 'read-protected' in t or 'protected' in t or 'denied' in t: return 'locked'
    if 'no eeprom/flash device found' in t or 'no flash chip' in t: return 'notfound'
    return 'other'


def dump_flash(dest, gui=True):
    """Legge (solo lettura) la flash del BIOS con flashrom, chiedendo l'autorizzazione di amministratore
    nel modo nativo del desktop (polkit) o con sudo da terminale."""
    import privileged
    if not shutil.which('flashrom'):
        raise RuntimeError(_('flashrom non installato (sudo apt install flashrom)'))
    log(_('lettura della flash con flashrom…'))
    if os.path.exists(dest): os.remove(dest)
    owner = f'{os.getuid()}:{os.getgid()}'
    try:
        privileged.run(['/bin/sh', '-c', 'flashrom -p internal -r "$1" >&2 && chown "$2" "$1"',
                        'sh', dest, owner], gui=gui)
    except (privileged.AuthCancelled, privileged.NoAuthAgent):
        raise
    except RuntimeError as e:
        text = str(e).strip()
        last = (text.splitlines() or [''])[-1]
        raise FlashError(_classify_flash_error(text), last)
    if not os.path.exists(dest) or os.path.getsize(dest) == 0:
        raise FlashError('other', _('flashrom non ha prodotto il file'))
    return dest


def extract(bios, ifr_dir=IFR_DIR):
    """Estrae dal BIOS (zip/exe/capsula/immagine) i menu IFR di tutti i moduli in ifr_dir."""
    t = ensure_tools()
    rom = find_rom(bios)
    log(_('immagine firmware: {f}').format(f=rom))
    work = WORK_DIR; os.makedirs(work, exist_ok=True)
    img = os.path.join(work, 'fw.bin'); shutil.copyfile(rom, img)
    dump = img + '.dump'; shutil.rmtree(dump, ignore_errors=True)
    subprocess.run([t['uefiextract'], img, 'all'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.isdir(dump): raise RuntimeError(_('UEFIExtract non ha prodotto output'))
    shutil.rmtree(ifr_dir, ignore_errors=True); os.makedirs(ifr_dir)
    mods = set()
    for root, _dirs, fs in os.walk(dump):
        sec = os.path.basename(root)
        if 'body.bin' not in fs or not ('PE32 image section' in sec or 'TE image section' in sec): continue
        body = os.path.join(root, 'body.bin'); fdir = os.path.dirname(root)
        name = os.path.basename(fdir)
        for info in glob.glob(os.path.join(fdir, '*', 'info.txt')):
            m = re.search(r'Text: (.+)', open(info, errors='replace').read())
            if m: name = m.group(1).strip(); break
        for old in glob.glob(body + '.*.txt'): os.remove(old)
        subprocess.run([t['ifrextractor'], body, 'verbose'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        outs = glob.glob(body + '.*ifr*.txt')
        safe = re.sub(r'[^A-Za-z0-9_]', '_', name)
        for o in outs: shutil.copyfile(o, os.path.join(ifr_dir, f'{safe}__{os.path.basename(o)}'))
        if outs: mods.add(name)
    shutil.rmtree(dump, ignore_errors=True); os.remove(img)
    if not mods:
        raise RuntimeError(_('Nessun menu (IFR) trovato nel firmware: formato non supportato'))
    log(_('IFR estratto da {n} moduli: {m}').format(n=len(mods), m=', '.join(sorted(mods))))
