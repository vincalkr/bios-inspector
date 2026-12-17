"""Informazioni sulla macchina: DMI (scheda/BIOS) e CPU, con la variante di menu AMD da usare."""
import re

DMI_KEYS = ('sys_vendor', 'product_name', 'board_vendor', 'board_name',
            'bios_vendor', 'bios_version', 'bios_date')


def read_dmi():
    dmi = {}
    for k in DMI_KEYS:
        try:
            dmi[k] = open(f'/sys/class/dmi/id/{k}').read().strip()
        except OSError:
            dmi[k] = ''
    return dmi


def cpu_info():
    info = dict(name='?', vendor='', family=None, model=None)
    try:
        for line in open('/proc/cpuinfo'):
            k, _sep, v = line.partition(':'); k, v = k.strip(), v.strip()
            if k == 'model name': info['name'] = v
            elif k == 'vendor_id': info['vendor'] = v
            elif k == 'cpu family': info['family'] = int(v)
            elif k == 'model': info['model'] = int(v)
            if k == 'power management': break  # fine del primo core
    except OSError:
        pass
    return info


# I BIOS AMD contengono i menu CBS/AOD per più famiglie di CPU, distinti da un suffisso
# nel nome del modulo o della variabile (CbsSetupDxeRPL, AmdSetupSTXKRK, AodSetupRpl…).
VARIANT_TAGS = ('RPL', 'PHX', 'STX', 'KRK', 'RMB', 'VMR', 'CZN', 'MTS', 'GNR', 'HPT')
RX_TAGS = re.compile(r'((?:' + '|'.join(VARIANT_TAGS) + r')+)$', re.I)

# (famiglia, primo modello, ultimo modello) -> suffisso del menu da usare
AMD_VARIANTS = [
    (0x19, 0x20, 0x2F, 'VMR'),  # Vermeer (Ryzen 5000 desktop)
    (0x19, 0x40, 0x4F, 'RMB'),  # Rembrandt
    (0x19, 0x50, 0x5F, 'CZN'),  # Cezanne
    (0x19, 0x60, 0x6F, 'RPL'),  # Raphael (Ryzen 7000 desktop)
    (0x19, 0x70, 0x7F, 'PHX'),  # Phoenix / Hawk Point (Ryzen 7040/8040/8000G)
    (0x1A, 0x20, 0x2F, 'STX'),  # Strix Point (Ryzen AI 300)
    (0x1A, 0x40, 0x4F, 'RPL'),  # Granite Ridge (Ryzen 9000): su AM5 usa i menu Raphael
    (0x1A, 0x60, 0x6F, 'KRK'),  # Krackan Point
    (0x1A, 0x70, 0x7F, 'STX'),  # Strix Halo
]


def variant_tags(name):
    """Suffissi di variante contenuti alla fine di un nome (es. 'AmdSetupSTXKRK' -> {'STX','KRK'})."""
    m = RX_TAGS.search(name or '')
    if not m: return set()
    s = m.group(1).upper()
    return {t for t in VARIANT_TAGS if t in s}


def cpu_variant(info=None):
    """Suffisso dei menu AMD pertinente per la CPU installata, o None (Intel / sconosciuta)."""
    info = info or cpu_info()
    if info['vendor'] != 'AuthenticAMD' or info['family'] is None:
        return None
    for fam, lo, hi, tag in AMD_VARIANTS:
        if info['family'] == fam and lo <= info['model'] <= hi:
            return tag
    return None
