import shutil, urllib.request

# Funzione di log: la GUI la sostituisce per mostrare i messaggi come notifiche.
LOG = print


def log(msg):
    LOG(msg)


def fetch(url, dest):
    log(f'download {url}')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req) as r, open(dest, 'wb') as f:
        shutil.copyfileobj(r, f)
    return dest
