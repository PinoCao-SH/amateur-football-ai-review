"""Pack ordered PNG cards without modifying their bytes. Python standard library."""
import argparse
from base64 import b64encode
from pathlib import Path
from html import escape
import struct

def pack(paths, title, output):
    cards = []
    for i, path in enumerate(paths, 1):
        data = path.read_bytes()
        if data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR' or data[-8:-4] != b'IEND':
            raise ValueError(f'Invalid PNG: {path}')
        w, h = struct.unpack('>II', data[16:24])
        if not w or h * 3 != w * 4:
            raise ValueError(f'Expected portrait 3:4 PNG: {path}')
        src = b64encode(data).decode('ascii')
        cards.append(f'<img width="{w}" height="{h}" alt="{escape(title)} · {i}/{len(paths)}" src="data:image/png;base64,{src}">')
    if output.suffix.lower() != '.html':
        raise ValueError('Output must be an .html file')
    page = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>""" + escape(title) + """</title><style>
body{background:#050c15;margin:0}main{max-width:810px;margin:auto;padding-bottom:env(safe-area-inset-bottom)}
img{display:block;width:100%;height:auto}img+img{margin-top:6px}
@media print{@page{size:210mm 280mm;margin:0}main{max-width:none;padding:0}img+img{margin:0;break-before:page}}
</style><body><main>""" + '\n'.join(cards) + '</main></body></html>'
    output.write_text(page, encoding='utf-8')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cards', type=Path, nargs='+')
    ap.add_argument('--title', default='比赛热区图')
    ap.add_argument('-o', type=Path, required=True)
    args = ap.parse_args()
    pack(args.cards, args.title, args.o)
