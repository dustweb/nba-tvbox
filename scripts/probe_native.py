"""One-time sample of public media formats: no tokens, URLs, or video data persisted."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request,urlopen
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from spider import nba
from scripts.update import write_json

def head_status(url):
    with urlopen(Request(url,headers=nba.HEADERS,method='HEAD'),timeout=12) as r:
        ct=r.headers.get_content_type()
        return 'head_ok' if r.status in (200,206) and ct.startswith('video/') else 'head_unverified'

def main():
    items=json.loads((ROOT/'data/index.json').read_text(encoding='utf-8')).get('items',[])
    sample=[x for x in items if x.get('kind') in ('replay','long','candidate')][:2]+[x for x in items if x.get('kind')=='highlight'][:2]
    out=[]; hls_denied=False; mp4_denied=False
    for x in sample:
        entry={'date':x.get('date'),'title':nba.safe_title(x),'kind':x.get('kind'),'groups':[]}
        try:
            data=nba.info(x['url'])
            entry['metadata']='ok';entry['duration']=nba.metadata_duration(data)
            for group in nba.native_groups(data):
                report={'key':group['key'],'segments':len(group['urls']),'format':group['format'],'probe':'not_checked'}
                if group['key']=='hls' and not hls_denied:
                    try:
                        nba.check_manifest(group['urls'][0]);report['probe']='manifest_ok'
                    except Exception as exc:
                        report['probe']=nba.failure_code(exc)
                        if report['probe'] in ('http_401','http_403','http_429'): hls_denied=True
                elif group['format']=='video/mp4' and not mp4_denied:
                    try:
                        report['probe']=head_status(group['urls'][0])
                    except Exception as exc:
                        report['probe']=nba.failure_code(exc)
                        if report['probe'] in ('http_401','http_403','http_429'): mp4_denied=True
                entry['groups'].append(report)
        except Exception as exc: entry['metadata']=nba.failure_code(exc)
        out.append(entry)
    result={'checked_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),'samples':out,'note':'Only public provider-advertised media formats; HEAD/manifest results are not playback acceptance.'}
    write_json(ROOT/'data/native-health.json',result)
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
