"""Explicit local-only diagnostic; no cloud schedule, relay or saved media URLs."""
import argparse,json,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from replay_home import cctv

def main():
    p=argparse.ArgumentParser(description='Check a public CCTV long-game VOD on your actual authorized viewing network.')
    p.add_argument('--team',default='');p.add_argument('--date',default='')
    p.add_argument('--limit',type=int,choices=(1,2,3),default=1)
    p.add_argument('--output',type=Path,default=Path('replay-local-report.json'))
    args=p.parse_args()
    rows=cctv.candidates(json.loads((ROOT/'data/index.json').read_text(encoding='utf-8')))
    rows=[x for x in rows if args.team.lower() in x['title'].lower() and (not args.date or x['date']==args.date)]
    result={'checked_at':datetime.now(timezone.utc).isoformat(),'network':'local_viewer','samples':[],'note':'Finite clear HLS duration checked only; no decoded frames or full-game content validation. No media addresses or credentials.'}
    for x in rows[:args.limit]:
        row={'title':x['title'],'date':x['date'],'expected_duration':x['duration']}
        try:
            data=cctv.validate(x)
            row.update(status='vod_manifest_ok',manifest_duration=data['duration'],segments=data['segments'])
        except Exception as e:
            row['status']=cctv.status(e)
            result['samples'].append(row)
            if cctv.refused(e) or row['status'] in ('page_region_restricted','provider_restricted','encrypted_or_restricted_hls'):break
            continue
        result['samples'].append(row)
    body=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    args.output.write_text(body,encoding='utf-8');print(body)
if __name__=='__main__':main()
