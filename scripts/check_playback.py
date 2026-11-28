"""Run on the actual home network to distinguish metadata from CDN reachability.
Only requests public original manifests or HEAD for public MP4s, never bypasses access denial.
"""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from spider import nba,official_clips
from scripts.probe_native import head_status

def check(records,limit=3):
    report=[]
    for item in records[:limit]:
        row={'title':nba.safe_title(item),'date':item['date'],'metadata':'unknown','formats':[]}
        try:
            data=nba.info(item['url']);row['metadata']='ok';row['duration']=nba.metadata_duration(data)
            for group in nba.native_groups(data):
                status='unknown'
                try:
                    if group['key']=='hls':
                        nba.check_manifest(group['urls'][0]);status='manifest_ok'
                    else:status=head_status(group['urls'][0])
                except Exception as exc:status=nba.failure_code(exc)
                row['formats'].append({'format':group['key'],'parts':len(group['urls']),'status':status})
                if status in ('http_401','http_403','http_429'):break
        except Exception as exc:row['metadata']=nba.failure_code(exc)
        report.append(row)
        if row['metadata'] in ('http_401','http_403','http_429') or any(x['status'] in ('http_401','http_403','http_429') for x in row['formats']):break
    return report

def clip_probe():
    result=[]
    for item in official_clips.CLIPS:
        try: status=head_status(item['url'])
        except Exception as exc: status=nba.failure_code(exc)
        result.append({'id':item['id'],'title':item['title'],'status':status})
        if status in ('http_401','http_403','http_429'):break
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--team',default='')
    p.add_argument('--kind',choices=['match','game_highlight','top','all'],default='match')
    p.add_argument('--limit',type=int,choices=range(1,6),default=3)
    p.add_argument('--output',type=Path)
    p.add_argument('--clips-only',action='store_true')
    args=p.parse_args()
    records=json.loads((ROOT/'data/index.json').read_text(encoding='utf-8')).get('items',[])
    selected=[x for x in records if nba.official_page(x.get('url')) and nba.in_category(x,args.kind) and nba.matches(x,query=args.team)]
    report={'cctv':[] if args.clips_only else check(selected,args.limit),'official_clips':clip_probe(),'note':'HEAD or manifest reachability is not decoded video playback; no media URLs or credentials in report.'}
    content=json.dumps(report,ensure_ascii=False,indent=2)+'\n'
    print(content)
    if args.output:args.output.write_text(content,encoding='utf-8')
if __name__=='__main__':main()
