#!/usr/bin/env python3
"""Releve les identifiants App Store reellement en vente (iTunes lookup us/fr/gb)
et ecrit src/data/ios-live.json. Les liens App Store du site (pages /apps, llms.txt)
ne s affichent que pour ces identifiants : une fiche pas encore en vente renvoie 404.
Relancer apres chaque mise en vente iOS : python3 scripts/ios-live.py"""
import json, re, urllib.request, datetime, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
ids = set()
for f in ['src/data/android-apps.js', 'src/data/all-apps.js']:
    s = (root / f).read_text()
    ids |= set(re.findall(r"asc:\s*'(\d+)'", s)) | set(re.findall(r"apps\.apple\.com/app/id(\d+)", s))
ids = sorted(ids)
live = set()
for cc in ['us', 'fr', 'gb']:
    for i in range(0, len(ids), 100):
        u = 'https://itunes.apple.com/lookup?country=%s&id=%s' % (cc, ','.join(ids[i:i + 100]))
        d = json.load(urllib.request.urlopen(u, timeout=30))
        live |= {str(r['trackId']) for r in d.get('results', [])}
out = {'checked': datetime.date.today().isoformat(), 'total': len(ids), 'live': sorted(live)}
(root / 'src/data/ios-live.json').write_text(json.dumps(out, indent=1) + '\n')
print('ids', len(ids), 'live', len(live), sorted(live))
