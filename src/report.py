"""Export del report HTML statico."""
import json, os

from paths import TEMPLATES_DIR


def export_html(meta, rows, out):
    tpl = open(os.path.join(TEMPLATES_DIR, 'report_template.html'), encoding='utf-8').read()
    payload = json.dumps(dict(meta=meta, rows=rows), ensure_ascii=False, default=str).replace('</', '<\\/')
    open(out, 'w', encoding='utf-8').write(tpl.replace('/*__DATA__*/null', payload))
