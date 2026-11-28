#!/usr/bin/env python3
"""Refresh official metadata and sample HLS manifests; never store media URLs."""
import argparse, json, sys, time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from spider import nba

def write_json(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    tmp.replace(path)

def choose_probes(items, limit):
    # Check all untested match candidates first; rotate failed/old probes so they cannot starve newer clips.
    groups = [
        [x for x in items if x.get('kind') in ('candidate','long','replay')],
        [x for x in items if x.get('kind') in ('highlight','top')],
    ]
    ordered = []
    for group in groups:
        group.sort(key=lambda x: x.get('date',''), reverse=True)
        group.sort(key=lambda x: x.get('checked_at') or '')
        ordered.append(group)
    matches, clips = ordered
    clip_quota = min(len(clips), max(1, limit//4)) if limit > 1 else 0
    picked = matches[:max(0,limit-clip_quota)] + clips[:clip_quota]
    rest = matches[max(0,limit-clip_quota):] + clips[clip_quota:]
    return (picked + rest)[:limit]

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--probe', type=int, default=12)
    args=p.parse_args()
    target=ROOT/'data/index.json'
    old=json.loads(target.read_text(encoding='utf-8')) if target.exists() else {'items':[]}
    live=nba.parse_catalog(nba.fetch(nba.CATALOG))
    if not live: raise RuntimeError('NBA catalogue returned no items; preserving previous index')
    merged={x['url']:x for x in old['items'] if nba.official_page(x.get('url',''))}
    for x in live:
        previous=merged.get(x['url'],{})
        for key in ('duration','probe_status','checked_at','duration_source','failures','last_error'):
            if key in previous: x[key]=previous[key]
        if not x.get('image'): x['image']=previous.get('image','')
        x['kind']=nba.category(x['title'],x.get('duration',0))
        merged[x['url']]=x
    now=datetime.now(timezone(timedelta(hours=8)))
    stamp=now.isoformat(timespec='seconds')
    cutoff=(now-timedelta(days=30)).date().isoformat()
    items=sorted([x for x in merged.values() if x.get('date','')>=cutoff],key=lambda x:x['date'],reverse=True)
    if not items: raise RuntimeError('No recent entries; preserving previous index')
    attempts=0; consecutive_403=0
    eligible=[x for x in items if x.get('last_error')!='http_403' or (x.get('checked_at') or '') < (now-timedelta(hours=24)).isoformat(timespec='seconds')]
    for x in choose_probes(eligible,max(0,min(args.probe,20))):
        attempts+=1; x['checked_at']=stamp
        stage='metadata'
        try:
            data=nba.info(x['url'])
            url=nba.hls(data)
            duration=nba.metadata_duration(data)
            if duration:
                x['duration']=duration; x['duration_source']='official_metadata'
            if data.get('image') and not x.get('image'): x['image']=data['image']
            x['probe_status']='url_ok'
            # Stop repeating refused CDN requests in the same cloud run.
            if consecutive_403>=3:
                x['probe_status']='not_rechecked'; x.pop('last_error',None)
                x['kind']=nba.category(x['title'],x.get('duration',0))
                continue
            stage='manifest'
            probe=nba.check_manifest(url)
            if not duration and probe['duration']:
                x['duration']=probe['duration']; x['duration_source']='hls_vod_playlist'
            x['probe_status']='manifest_ok'; x['failures']=0; x.pop('last_error',None); consecutive_403=0
        except Exception as exc:
            x['probe_status']='manifest_unavailable' if stage=='manifest' else 'unavailable'
            x['failures']=int(x.get('failures',0))+1
            x['last_error']=nba.failure_code(exc)
            if stage=='manifest': consecutive_403=consecutive_403+1 if x['last_error']=='http_403' else 0
            print('Probe failed:',x['url'],x['last_error'],file=sys.stderr)
        x['kind']=nba.category(x['title'],x.get('duration',0))
        time.sleep(0.6)
    result={'source':nba.CATALOG,'updated_at':stamp,'items':items}
    health={'updated_at':stamp,'catalogue':'ok','total':len(items),'categories':dict(Counter(x['kind'] for x in items)),'probe_status':dict(Counter(x.get('probe_status','untested') for x in items)),'attempts_this_run':attempts,'known_duration':sum(bool(x.get('duration')) for x in items),'note':'Manifest availability is not device playback confirmation.'}
    write_json(target,result); write_json(ROOT/'data/health.json',health)
    print(json.dumps(health,ensure_ascii=False))
if __name__=='__main__': main()
