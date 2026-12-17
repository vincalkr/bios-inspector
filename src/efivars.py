"""Lettura delle variabili EFI correnti.

Su quasi tutte le distribuzioni le variabili del setup sono leggibili da utente normale.
Dove non lo sono (permessi 0600), l'app le legge una volta con l'autorizzazione di
amministratore (vedi privileged.read_files) e le tiene in memoria per la sessione.
"""
import glob, os

from paths import EFIVARS_DIR

# contenuti letti come root in questa sessione: {percorso: bytes completi}
ROOT_CACHE = {}


def _split(base):
    return base[:-37], base[-36:].lower()


def load_vars(efidir=EFIVARS_DIR):
    """{(nome, guid): bytes} per ogni variabile leggibile (senza i 4 byte di attributi)."""
    out = {}
    for p in glob.glob(os.path.join(efidir, '*-*-*-*-*-*')):
        key = _split(os.path.basename(p))
        try:
            with open(p, 'rb') as f:
                out[key] = f.read()[4:]  # primi 4 byte = attributi
        except PermissionError:
            if p in ROOT_CACHE: out[key] = ROOT_CACHE[p][4:]
        except OSError:
            pass
    return out


def unreadable(names, efidir=EFIVARS_DIR):
    """Percorsi delle variabili (tra quelle con nome/guid in `names`) non leggibili e non ancora in cache."""
    res = []
    for p in glob.glob(os.path.join(efidir, '*-*-*-*-*-*')):
        if _split(os.path.basename(p)) in names and p not in ROOT_CACHE and not os.access(p, os.R_OK):
            res.append(p)
    return sorted(res)


def read_as_root(paths, gui=True):
    """Legge le variabili indicate con l'autorizzazione di amministratore (una sola richiesta)."""
    import privileged
    ROOT_CACHE.update(privileged.read_files(paths, gui=gui))
    return len(paths)
