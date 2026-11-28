#!/usr/bin/env python3
"""Refresh public metadata only; never store signed or temporary media URLs."""
import argparse, json, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from spider import nba


def main():
    p = argparse.ArgumentParser(); p.add_argument('--probe', type=int, default=8); args = p.parse_args()
    target = ROOT/'data/index.json'
    old = json.loads(target.read_text(encoding='utf-8')) if target.exists() else {'items': []}
    live = nba.parse_catalog(nba.fetch(nba.CATALOG))
    if not live:
        raise RuntimeError('NBA catalogue returned no items; preserving previous index')
    merged = {x['url']:x for x in old['items'] if nba.official_page(x.get('url',''))}
    for x in live:
        previous = merged.get(x['url'], {})
        x['duration'] = previous.get('duration', 0)
        x['kind'] = nba.category(x['title'], x['duration'])
        merged[x['url']] = x
    attempts = 0
    for x in merged.values():
        if x['kind'] != 'candidate' or x['duration'] or attempts >= args.probe: continue
        attempts += 1
        try:
            data = nba.info(x['url']); nba.hls(data)
            x['duration'] = nba.duration_seconds(data.get('totalLength') or data.get('duration'))
            x['kind'] = nba.category(x['title'], x['duration'])
        except Exception as exc: print('Probe failed:', x['url'], str(exc), file=sys.stderr)
        time.sleep(0.6)
    now = datetime.now(timezone(timedelta(hours=8)))
    cutoff = (now - timedelta(days=30)).date().isoformat()
    items = sorted([x for x in merged.values() if x.get('date','') >= cutoff], key=lambda x:x['date'], reverse=True)
    if not items: raise RuntimeError('No recent entries; preserving previous index')
    result = {'source': nba.CATALOG, 'updated_at': now.isoformat(timespec='seconds'), 'items':items}
    temp = target.with_suffix('.tmp'); temp.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n',encoding='utf-8'); temp.replace(target)
    print('Indexed %d official pages; %d duration probes' % (len(items), attempts))
if __name__ == '__main__': main()
