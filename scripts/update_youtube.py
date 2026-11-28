#!/usr/bin/env python3
"""Collect public official NBA channel metadata. Never fetch YouTube media."""
import json,sys
from datetime import datetime,timedelta,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from spider import nba
from scripts.update import write_json

def main():
    path=ROOT/'data/youtube.json'
    try: old=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError): old={'items':[]}
    now=datetime.now(timezone.utc)
    stamp=now.isoformat(timespec='seconds')
    cutoff=(now-timedelta(days=30)).date().isoformat()
    old_items={x['id']:x for x in old.get('items',[]) if isinstance(x,dict) and isinstance(x.get('id'),str) and x.get('date','')>=cutoff}
    try:
        fresh=nba.youtube_items(nba.fetch(nba.YOUTUBE_FEED))
        if not fresh: raise ValueError('Empty official feed')
        old_items.update({x['id']:x for x in fresh})
        result={'source':nba.YOUTUBE_FEED,'status':'ok','updated_at':stamp,'checked_at':stamp,'items':sorted(old_items.values(),key=lambda x:x['date'],reverse=True)[:500]}
    except Exception as exc:
        result={'source':nba.YOUTUBE_FEED,'status':nba.failure_code(exc),'updated_at':old.get('updated_at'),'checked_at':stamp,'items':sorted(old_items.values(),key=lambda x:x['date'],reverse=True)[:500]}
        print('YouTube public feed unavailable:',result['status'])
    write_json(path,result)
    print('Official NBA YouTube entries:',len(result['items']),'status:',result['status'])
if __name__=='__main__': main()
