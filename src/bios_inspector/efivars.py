"""Lettura delle variabili EFI correnti."""
import glob, os

from .paths import EFIVARS_DIR


def load_vars(efidir=EFIVARS_DIR):
    """{(nome, guid): bytes} per ogni variabile leggibile (senza i 4 byte di attributi)."""
    out = {}
    for p in glob.glob(os.path.join(efidir, '*-*-*-*-*-*')):
        base = os.path.basename(p)
        name, guid = base[:-37], base[-36:].lower()
        try:
            with open(p, 'rb') as f:
                out[(name, guid)] = f.read()[4:]  # primi 4 byte = attributi
        except OSError:
            pass
    return out
