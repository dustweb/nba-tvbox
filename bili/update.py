"""Bounded public official-upload discovery and actual video-frame validation."""
import argparse,json,re,shutil,subprocess,sys,time
from datetime import datetime,timezone,timedelta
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

def decode(url,bvid,seek=0):
    if not o.url_ok(url,True):return 0
    if not shutil.which('ffmpeg'):raise RuntimeError('FFmpeg required')
    try:
        r=subprocess.run(['ffmpeg','-nostdin','-v','error','-rw_timeout','8000000','-protocol_whitelist','https,tls,tcp,crypto','-user_agent',o.AGENT,'-headers','Referer: '+o.page_url(bvid)+'\r\n','-ss',str(seek),'-i',url,'-map','0:v:0','-frames:v','12','-progress','pipe:1','-f','null','-'],capture_output=True,text=True,timeout=25)
        # Do not log ffmpeg output: stderr can contain temporary media URLs.
        if re.search(r'(?:HTTP error|Server returned)\s+(401|403|412|429)\b',r.stderr or '',re.I):
            m=re.search(r'(?:HTTP error|Server returned)\s+(401|403|412|429)\b',r.stderr,re.I)
            raise HTTPError('',int(m.group(1)),'media access refused',None,None)
        n=max([int(s) for s in re.findall(r'^frame=\s*(\d+)',r.stdout,re.M)]+[0])
        if r.returncode!=0 or n<=0:raise ValueError('decode_failed')
        return n
    except subprocess.TimeoutExpired:raise ValueError('decode_timeout')

def atomic(path,obj):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');tmp.replace(path)

def load(path,default):
    try:return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):return default

def elapsed(now,stamp):
    try:return now-datetime.fromisoformat(stamp.replace('Z','+00:00'))
    except (AttributeError,TypeError,ValueError):return timedelta(days=365)

def plan(candidates,states,items,now,limit):
    """New candidates first; dedicate a small quota to stale verified records."""
    def age(bv):return elapsed(now,states.get(bv,{}).get('checked_at'))
    def rank(x):
        return (0 if x.get('kind')=='replay' else 1 if x.get('kind')=='game' else 2 if x.get('kind')=='top' else 3,-x.get('pubdate',0),x['bvid'])
    rows=[]
    for bv,x in candidates.items():
        if bv in items:continue
        state=states.get(bv,{})
        status=state.get('status')
        wait=timedelta(days=7 if status=='not_public_or_not_official' else 2)
        if status and age(bv)<wait:continue
        rows.append(x)
    rows.sort(key=rank)
    # Avoid filling the entire budget with old classics: reserve half for newest eligible videos.
    new_recent=sorted(rows,key=lambda x:x.get('pubdate',0),reverse=True)
    selected=[]
    for x in rows[:max(1,limit//3)]+new_recent+rows:
        if x['bvid'] not in selected:selected.append(x['bvid'])
    due=[bv for bv,x in items.items() if elapsed(now,x.get('checked_at'))>=timedelta(days=7)]
    due.sort(key=lambda bv:items[bv].get('checked_at',''))
    recheck=due[:min(2,limit)]
    return recheck+selected[:max(0,limit-len(recheck))]

def archive_plan(groups,progress,budget):
    def key(g):return g['type']+':'+str(g['id'])
    def order(g):
        state=progress.get(key(g),{})
        return (state.get('last_read',''),0 if re.search(r'回放|经典|全场|整场|十佳|五佳|比赛',g['name']) else 1)
    selected=[]
    for g in sorted(groups,key=order)[:budget]:
        state=progress.get(key(g),{})
        limit=max(1,min(10,(int(g['total'] or 0)+19)//20))
        p=state.get('next_page',1)
        if not isinstance(p,int) or not 1<=p<=limit:p=1
        # Use page 2 first for large collections, because list discovery already returns the newest entries.
        if not state and limit>1:p=2
        selected.append((g,p))
    return selected

def discover(mid,report,progress=None):
    progress=progress if progress is not None else {}
    candidates={};groups=[]
    first=o.collection_list(mid)
    candidates.update(o.collection_records(mid,first))
    groups.extend(o.collection_groups(mid,first))
    listing=first.get('items_lists') or {}
    page=listing.get('page') or first.get('page') or {}
    total=page.get('total',0) if isinstance(page,dict) else 0
    report['collection_pages']=1
    if len(groups)>=12 or (isinstance(total,int) and total>12):
        time.sleep(.6)
        second=o.collection_list(mid,2)
        candidates.update(o.collection_records(mid,second))
        groups.extend(o.collection_groups(mid,second));report['collection_pages']=2
    def priority(g):
        return (0 if re.search(r'回放|经典|全场|整场',g['name']) else 1 if re.search(r'赛后|比赛|集锦|十佳|五佳',g['name']) else 2,-len(g['archives']))
    valid_groups=[g for g in groups if isinstance(g['id'],int) and g['id']>0]
    valid_groups=list({g['type']+':'+str(g['id']):g for g in valid_groups}.values())
    valid_groups.sort(key=priority)
    report['collections_found']=[{'type':g['type'],'id':g['id'],'name':g['name'],'total':g['total']} for g in valid_groups[:24]]
    report['archive_pages']=[]
    # Always refresh the daily Top 10 first page if present; rotate deeper pages across the remaining budget.
    daily=next((g for g in valid_groups if re.search(r'十佳球|五佳球',g['name'])),None)
    tasks=[]
    if daily:tasks.append((daily,1,False))
    for g,page in archive_plan(valid_groups,progress,3):
        if not any(x['id']==g['id'] and p==page for x,p,_ in tasks):tasks.append((g,page,True))
    for g,page,advance in tasks[:4]:
        key=g['type']+':'+str(g['id'])
        try:
            time.sleep(.6)
            data=o.collection_archive(mid,g,page)
            archives=data.get('archives') or []
            candidates.update(o.archive_records(archives))
            report['archive_pages'].append({'name':g['name'],'page':page,'status':'ok','count':len(archives)})
            if advance:
                max_page=max(1,min(10,(int(g['total'] or 0)+19)//20))
                progress[key]={'next_page':page+1 if page<max_page and len(archives)>=20 else 1,'last_read':datetime.now(timezone.utc).isoformat(timespec='seconds')}
        except Exception as exc:
            report['archive_pages'].append({'name':g['name'],'page':page,'status':error(exc)})
            if denied(exc):
                report['collections']='partial_'+error(exc)
                return candidates,True
    return candidates,False

def inspect_classic(report):
    # Public provenance only. No media request for this separately published sample.
    sample='BV1pDGy6cE1n'
    v=o.view(sample);owner=v.get('owner') or {};rights=v.get('rights') or {}
    report['classic_metadata']={'bvid':sample,'title':v.get('title'),'owner':owner.get('name'),'owner_mid':owner.get('mid'),'duration':v.get('duration'),'pages':len(v.get('pages') or []),'no_reprint':bool(rights.get('no_reprint')),'restricted':o.restricted(v) or o.restricted(rights),'status':'metadata_only_not_admitted'}

def parse_stamp(value):
    try:
        d=datetime.fromisoformat(value.replace('Z','+00:00'))
        return d if d.tzinfo is not None else None
    except (AttributeError,TypeError,ValueError):return None

def denial_status(status):
    return isinstance(status,str) and (bool(re.search(r'http_(401|403|412|429)(?!\d)',status)) or ('api_code_' in status and status not in ('api_code_-404','api_code_-400')))

def cooldown_deadline(now,state,last):
    deadline=parse_stamp(state.get('blocked_until'))
    if deadline and deadline>now:return deadline
    # Migrate old state (before a persisted global cooldown was introduced).
    statuses=[last.get('status'),last.get('collections'),*[x.get('status') for x in last.get('samples',[]) if isinstance(x,dict)]]
    checked=parse_stamp(last.get('checked_at'))
    if checked and (last.get('status')=='upstream_stopped' or any(denial_status(x) for x in statuses)):
        candidate=checked+timedelta(hours=24)
        if candidate>now:return candidate
    return None

def verify_parts(item,remaining):
    parts=o.parts_for(item)
    if not parts:raise ValueError('invalid_parts')
    if len(parts)>remaining:raise ValueError('part_budget')
    validated=[]
    for part in parts:
        url=o.original_media(item['bvid'],part)
        if not o.check_header(url,item['bvid']):raise ValueError('invalid_mp4_header')
        n=decode(url,item['bvid'])
        if not n:raise ValueError('decode_failed')
        validated.append({**part,'frames':n})
    return validated

def main():
    p=argparse.ArgumentParser();p.add_argument('--limit',type=int,default=12);p.add_argument('--preflight',action='store_true');args=p.parse_args()
    now=datetime.now(timezone.utc);stamp=now.isoformat(timespec='seconds')
    limit=max(1,min(args.limit,12))
    path=ROOT/'data/bili-nba.json';state_path=ROOT/'data/bili-state.json'
    old=load(path,{});last=load(ROOT/'data/bili-health.json',{})
    previous_state=load(state_path,{})
    deadline=cooldown_deadline(now,previous_state,last)
    if args.preflight:
        print('no' if deadline else 'yes');return
    if deadline:
        # Do not issue any Bilibili metadata or media requests during this interval.
        previous_state['blocked_until']=deadline.isoformat(timespec='seconds')
        report=dict(last)
        report.update(status='cooldown',previous_status=last.get('previous_status',last.get('status')),last_run_at=stamp,cooldown_until=previous_state['blocked_until'],added=0)
        atomic(state_path,previous_state)
        atomic(ROOT/'data/bili-health.json',report)
        print(json.dumps(report,ensure_ascii=False));return
    if not shutil.which('ffmpeg'):raise RuntimeError('FFmpeg required; preserve old catalogue')
    states=previous_state.get('checks',{})
    progress=previous_state.get('archive_progress',{})
    if not isinstance(progress,dict):progress={}
    if not isinstance(states,dict):states={}
    items={x['bvid']:x for x in old.get('items',[]) if o.verified(x) and x['owner_mid']==o.OFFICIAL_MID}
    if not states:
        for x in last.get('samples',[]):
            if o.valid_bv(x.get('bvid')):states[x['bvid']]={'status':x.get('status'),'checked_at':last.get('checked_at','')}
    for bv,x in items.items():states.setdefault(bv,{'status':'decode_ok','checked_at':x['checked_at']})
    before=set(items);mid=o.OFFICIAL_MID
    report={'checked_at':stamp,'status':'unknown','collections':'not_checked','samples':[],'verified':0,'recent':0}
    stopped=False; remaining=limit
    try:
        from bili import replay_audit
        used,stopped,replay_report=replay_audit.run(ROOT,now,limit,decode,error,denied,atomic,load)
        remaining-=used
        report['replay_audit']=replay_report
        report['collections']='not_checked' if stopped else 'ok'
        candidates={} if stopped or remaining<=0 else None
        if candidates is None:candidates,stopped=discover(mid,report,progress)
        report['candidate_count']=len(candidates)
        report['candidate_kinds']={k:sum(x['kind']==k for x in candidates.values()) for k in ('replay','game','fragment','top','highlight','other')}
        for bv in ([] if stopped or remaining<=0 else plan(candidates,states,items,now,remaining)):
            time.sleep(.6)
            entry={'bvid':bv,'status':'unknown'}
            try:
                v=o.view(bv);item=o.record(bv,v,mid)
                if not item:raise ValueError('not_public_or_not_official')
                entry.update(date=item['date'],kind=item['kind'],duration=item['duration'])
                parts=o.parts_for(item)
                entry['parts']=len(parts)
                if len(parts)>remaining:
                    # Do not mark as a failed video; retry in a later budget.
                    entry['status']='part_budget'
                    report['samples'].append(entry)
                    continue
                remaining-=len(parts)
                validated=verify_parts(item,len(parts))
                n=sum(p['frames'] for p in validated)
                items[bv]={**item,'parts':validated,'status':'decode_ok','frames':n,'checked_at':stamp}
                entry.update(status='decode_ok',frames=n)
            except Exception as exc:
                entry['status']=error(exc)
                # Explicit restriction, denial, or failed media removes this record from verified results.
                items.pop(bv,None)
                if denied(exc):stopped=True
            states[bv]={'status':entry['status'],'checked_at':stamp}
            report['samples'].append(entry)
            if stopped or remaining<=0:break
        if not stopped and remaining>0:
            # Preserve the known classic rights audit; separately check a team sample once.
            report['classic_metadata']=last.get('classic_metadata',{'status':'not_checked'})
            team=last.get('team_metadata',{})
            if not team or elapsed(now,team.get('checked_at'))>=timedelta(days=7):
                try:
                    bv='BV1iAgY61E9y'
                    v=o.view(bv);owner=v.get('owner') or {};rights=v.get('rights') or {}
                    team={'bvid':bv,'owner':owner.get('name'),'owner_mid':owner.get('mid'),'title':v.get('title'),'duration':v.get('duration'),'no_reprint':bool(rights.get('no_reprint')),'restricted':o.restricted(v) or o.restricted(rights),'checked_at':stamp,'status':'metadata_only_identity_review'}
                except Exception as exc:
                    team={'bvid':'BV1iAgY61E9y','status':error(exc),'checked_at':stamp}
                    if denied(exc):stopped=True
            report['team_metadata']=team
        report['status']='upstream_stopped' if stopped else 'ok' if items else 'no_verified_media'
    except Exception as exc:
        report['status']=error(exc);report['collections']=error(exc)
        if denied(exc):stopped=True
    rows=sorted(items.values(),key=lambda x:x['pubdate'],reverse=True)[:150]
    for x in rows:x['kind']=o.classify(x['title'],x['duration'])
    report['verified']=len(rows);report['added']=len(set(x['bvid'] for x in rows)-before)
    report['recent']=sum(o.recent(x) for x in rows)
    report['long_replay_candidates']=sum(o.classify(x['title'],x['duration'])=='replay' for x in rows)
    report['game_highlights']=sum(x['kind']=='game' for x in rows)
    report['game_fragments']=sum(x['kind']=='fragment' for x in rows)
    report['archive_cursor_count']=len(progress)
    report['previously_verified']=len(before)
    report['verified_multipart']=sum(len(o.parts_for(x))>1 for x in rows)
    report['verified_parts']=sum(len(o.parts_for(x)) for x in rows)
    report['media_budget_used']=limit-remaining
    if stopped:report['cooldown_until']=(datetime.now(timezone.utc)+timedelta(hours=24)).isoformat(timespec='seconds')
    report['note']='Original upload IDs and metadata only. Decode checks sample video frames; not TV acceptance or full-game proof. On upstream refusal stop requests; retain independently verified unexpired entries, recheck at playback.'
    states={k:v for k,v in states.items() if o.valid_bv(k) and elapsed(now,v.get('checked_at'))<timedelta(days=60)}
    atomic(path,{'updated_at':stamp,'owner_mid':mid,'items':rows})
    atomic(state_path,{'updated_at':stamp,'checks':states,'archive_progress':progress,'blocked_until':report.get('cooldown_until')})
    atomic(ROOT/'data/bili-health.json',report)
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
