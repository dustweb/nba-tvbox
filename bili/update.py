"""Bounded public official-upload discovery and actual video-frame validation."""
import argparse,json,re,shutil,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
from urllib.error import HTTPError,URLError
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from bili import official as o

def error(exc):
    if isinstance(exc,HTTPError):return 'http_'+str(exc.code)
    if isinstance(exc,o.ApiError):return 'api_code_'+str(exc.code)
    if isinstance(exc,URLError):return 'network_error'
    if isinstance(exc,TimeoutError):return 'timeout'
    if isinstance(exc,ValueError) and re.fullmatch(r'[a-z_]{1,40}',str(exc)):return str(exc)
    return 'unavailable'
def denied(exc):
    return isinstance(exc,HTTPError) and exc.code in (401,403,412,429) or isinstance(exc,o.ApiError) and exc.code not in (-404,-400)

def decode(url,bvid):
    if not o.url_ok(url,True):return 0
    if not shutil.which('ffmpeg'):raise RuntimeError('FFmpeg required')
    try:
        r=subprocess.run(['ffmpeg','-nostdin','-v','error','-rw_timeout','8000000','-protocol_whitelist','https,tls,tcp,crypto','-user_agent',o.AGENT,'-headers','Referer: '+o.page_url(bvid)+'\r\n','-i',url,'-map','0:v:0','-frames:v','12','-progress','pipe:1','-f','null','-'],capture_output=True,text=True,timeout=25)
        n=max([int(s) for s in re.findall(r'^frame=\s*(\d+)',r.stdout,re.M)]+[0])
        return n if r.returncode==0 else 0
    except subprocess.TimeoutExpired:return 0

def atomic(path,obj):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');tmp.replace(path)

def main():
    p=argparse.ArgumentParser();p.add_argument('--limit',type=int,default=6);args=p.parse_args()
    if not shutil.which('ffmpeg'):raise RuntimeError('FFmpeg required; preserve old catalogue')
    stamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
    path=ROOT/'data/bili-nba.json'
    try:old=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):old={}
    report={'checked_at':stamp,'status':'unknown','collections':'not_checked','samples':[],'verified':0,'recent':0}
    items={x['bvid']:x for x in old.get('items',[]) if o.verified(x)}
    mid=old.get('owner_mid')
    if not isinstance(mid,int):mid=None
    try:
        seed=o.record(o.SAMPLE,o.view(o.SAMPLE),mid)
        if not seed:raise ValueError('official_seed_not_public')
        mid=seed['owner_mid']
        items={k:v for k,v in items.items() if v['owner_mid']==mid}
        def validate(item):
            bv=item['bvid']
            try:
                u=o.original_media(bv,item)
                if not o.check_header(u,bv):raise ValueError('invalid_mp4_header')
                n=decode(u,bv)
                if not n:raise ValueError('decode_failed')
                items[bv]={**item,'status':'decode_ok','frames':n,'checked_at':stamp}
                report['samples'].append({'bvid':bv,'date':item['date'],'status':'decode_ok','frames':n})
            except Exception as exc:
                items.pop(bv,None);report['samples'].append({'bvid':bv,'status':error(exc)})
                if denied(exc):raise
        validate(seed)
        # The ordinary collections endpoint is queried once. If it rejects the request,
        # do not switch to signed or authenticated endpoints.
        try:
            candidates=o.collection_candidates(mid,o.collection_list(mid))
            report['collections']='ok';report['candidate_count']=len(candidates)
        except Exception as exc:
            candidates=[];report['collections']=error(exc)
        else:
            for bv in [x for x in candidates if x!=o.SAMPLE][:max(0,min(args.limit,8)-1)]:
                time.sleep(.6)
                try:
                    item=o.record(bv,o.view(bv),mid)
                    if not item:
                        items.pop(bv,None);report['samples'].append({'bvid':bv,'status':'not_public_or_not_official'});continue
                    validate(item)
                except Exception as exc:
                    report['samples'].append({'bvid':bv,'status':error(exc)})
                    if denied(exc):break
        report['status']='ok' if items else 'no_verified_media'
    except Exception as exc:
        report['status']=error(exc)
        if denied(exc):items={}
    rows=sorted(items.values(),key=lambda x:x['pubdate'],reverse=True)[:100]
    report['verified']=len(rows);report['recent']=sum(o.recent(x) for x in rows)
    report['long_replay_candidates']=sum(x['kind']=='replay' for x in rows)
    report['note']='Only original public upload IDs and metadata saved. Decoding sample frames does not verify whole-game playback.'
    atomic(path,{'updated_at':stamp,'owner_mid':mid,'items':rows})
    atomic(ROOT/'data/bili-health.json',report)
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
