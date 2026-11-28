"""Refresh a bounded sample of public ESPN NBA highlights; do not retry denials."""
import argparse,json,sys,time,subprocess,shutil
from collections import Counter
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from spider import espn,nba
from scripts.update import write_json

def denied(exc):return isinstance(exc,HTTPError) and exc.code in (401,403,429)

def decode_sample(url):
    """Optional first-two-second decode, no media saved. Only after MP4 header success."""
    if not shutil.which('ffmpeg'):return 'not_available'
    try:
        result=subprocess.run(['ffmpeg','-nostdin','-v','error','-rw_timeout','8000000','-i',url,'-t','2','-map','0:v:0','-f','null','-'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=25)
        return 'decode_ok' if result.returncode==0 else 'decode_failed'
    except subprocess.TimeoutExpired:return 'decode_timeout'

def main():
    p=argparse.ArgumentParser();p.add_argument('--events',type=int,default=10);p.add_argument('--probe',type=int,default=16);p.add_argument('--decode',action='store_true');args=p.parse_args()
    now=datetime.now(timezone.utc);stamp=now.isoformat(timespec='seconds')
    path=ROOT/'data/espn.json'
    try:old=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):old={'items':[],'events':{}}
    cutoff=(now-timedelta(days=14)).date().isoformat()
    kept={x['id']:x for x in old.get('items',[]) if espn.verified(x,now) and x['date']>=cutoff}
    states={k:v for k,v in old.get('events',{}).items() if isinstance(v,dict) and v.get('date','')>=cutoff}
    counts=Counter();reasons=Counter();schema=[];status='ok';stop=False;probe_count=0
    # Single-date scoreboard is more portable than a date range.
    # A refusal (401/403/429) stops requests; a malformed-date 400 is recorded.
    event_map={};day_results={}
    for offset in range(4):
        day=(now-timedelta(days=offset)).strftime('%Y%m%d')
        try:
            data=espn.get_json(espn.API+'scoreboard?dates='+day,api=True)
            day_events=espn.completed_events(data)
            event_map.update({e['event_id']:e for e in day_events})
            day_results[day]='ok'
        except Exception as exc:
            code=nba.failure_code(exc);day_results[day]=code
            if denied(exc):stop=True;status='scoreboard_'+code;break
        time.sleep(0.3)
    events=sorted(event_map.values(),key=lambda e:e['date'],reverse=True)
    counts['completed_events']=len(events)
    counts['scoreboard_days_ok']=sum(v=='ok' for v in day_results.values())
    if not counts['scoreboard_days_ok'] and status=='ok':
        status='scoreboard_unavailable'
    # A schema revision is a one-time metadata recheck; never retry a recorded access denial.
    due=[]
    for e in events:
        checked=espn.date_value(states.get(e['event_id'],{}).get('checked_at'))
        state=states.get(e['event_id'],{})
        if state.get('denied') and checked and now-checked<timedelta(hours=24):continue
        if not checked or now-checked>=timedelta(hours=24) or state.get('schema_revision')!=2:due.append(e)
    for e in due[:max(1,min(args.events,15))]:
        if stop or probe_count>=max(1,min(args.probe,24)):break
        ident=e['event_id']; counts['summaries_attempted']+=1
        try:
            data=espn.get_json(espn.API+'summary?event='+ident,api=True)
            clips=espn.candidates(e,data,reasons)
            if len(schema)<4 and isinstance(data,dict):
                videos=data.get('videos')
                schema.append({'event_id':ident,'summary_fields':sorted(data.keys())[:60],'videos_type':type(videos).__name__,'videos_count':len(videos) if isinstance(videos,list) else None,'first_video_fields':sorted(videos[0].keys())[:60] if isinstance(videos,list) and videos and isinstance(videos[0],dict) else []})
            counts['eligible_candidates']+=len(clips)
            # Drop no-longer-published records for a successfully refreshed event.
            valid_ids={x['id'] for x in clips}
            kept={i:x for i,x in kept.items() if x.get('event_id')!=ident or i in valid_ids}
            for clip in clips[:2]:
                if probe_count>=max(1,min(args.probe,24)):break
                probe_count+=1
                try:
                    if espn.mp4_header(clip['url']):
                        clip.update({'probe':'mp4_header_ok','checked_at':stamp});kept[clip['id']]=clip;counts['mp4_header_ok']+=1
                    else:
                        kept.pop(clip['id'],None);counts['non_video_response']+=1
                except Exception as exc:
                    kept.pop(clip['id'],None);counts[nba.failure_code(exc)]+=1
                    if denied(exc):stop=True;status='media_'+nba.failure_code(exc);break
                time.sleep(0.3)
            states[ident]={'date':e['date'],'checked_at':stamp,'schema_revision':2,'denied':stop}
        except Exception as exc:
            counts[nba.failure_code(exc)]+=1
            if denied(exc):
                stop=True;status='summary_'+nba.failure_code(exc)
                states[ident]={'date':e['date'],'checked_at':stamp,'schema_revision':2,'denied':True}
        time.sleep(0.5)
    items=sorted(kept.values(),key=lambda x:(x['date'],x['kind']=='recap',x['duration']),reverse=True)[:300]
    if status=='ok' and not items:status='no_verified_media'
    result={'source':'ESPN public NBA game summaries','status':status,'updated_at':stamp,'items':items,'events':states}
    health={'checked_at':stamp,'status':status,'verified_mp4':len(items),'categories':dict(Counter(x['kind'] for x in items)),'counts':dict(counts),'scoreboard_days':day_results,'filter_reasons':dict(reasons),'summary_schema':schema,'decode_sample':'not_requested','note':'MP4 header and optional short decode are cloud checks, not TV acceptance.'}
    if args.decode and items:
        health['decode_sample']=decode_sample(items[0]['url'])
    write_json(path,result);write_json(ROOT/'data/espn-health.json',health)
    print(json.dumps(health,ensure_ascii=False))
if __name__=='__main__':main()
