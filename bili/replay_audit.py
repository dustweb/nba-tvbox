"""Priority audit of exact official-team full-game candidates.

Called only after the existing global provider cooldown check, shares the same
media budget and denial-stop. Does not run a separate workflow or publish URLs.
"""
import json,re
from datetime import datetime,timezone,timedelta
from bili import official as o

def age(now,stamp):
    try:return now-datetime.fromisoformat(stamp.replace('Z','+00:00'))
    except (ValueError,TypeError,AttributeError):return timedelta(days=365)

def seek_points(duration):
    if type(duration) is not int or duration<5:raise ValueError('invalid_duration')
    return (0,max(1,duration//2),max(1,duration-10))

def verify_long_parts(item,budget,decode):
    parts=o.parts_for(item)
    needed=3*len(parts)
    if not parts or needed>budget:raise ValueError('part_budget')
    out=[]
    for part in parts:
        url=o.original_media(item['bvid'],part)
        if not o.check_header(url,item['bvid']):raise ValueError('invalid_mp4_header')
        frames=[]
        for seek in seek_points(part['duration']):
            n=decode(url,item['bvid'],seek=seek)
            if not n:raise ValueError('decode_failed')
            frames.append(n)
        out.append({**part,'frames':sum(frames),'seek_samples':3})
    return out

def publish_configs(root,atomic,items):
    # No empty replay station is published. If a previously published station loses
    # eligibility, the verified index becomes empty; don't silently swap in web links.
    if not items:return
    base='https://raw.githubusercontent.com/dustweb/nba-tvbox/main/'
    for suffix,prefix in (('',''),('-proxy','https://gh-proxy.com/'),('-ghfast','https://ghfast.top/')):
        config={'sites':[{'key':'nba_bili_replay','name':'NBA｜B站经典长时录像','type':3,
            'api':prefix+base+'bili/official.py','ext':json.dumps({'mode':'replay','index_url':prefix+base+'data/bili-replays.json','spoiler':True},ensure_ascii=False),
            'searchable':1,'quickSearch':1,'filterable':1,'timeout':60,'style':{'type':'rect','ratio':1.78}}]}
        atomic(root/('replay'+suffix+'.json'),config)

def run(root,now,budget,decode,error,denied,atomic,load):
    stamp=now.isoformat(timespec='seconds')
    path=root/'data/bili-replays.json'
    old=load(path,{})
    kept={x['bvid']:x for x in o.replay_index(old,now)}
    prev=load(root/'data/replay-health.json',{})
    checks=prev.get('checks',{})
    if not isinstance(checks,dict):checks={}
    used=0;stopped=False;results=[]
    for bv,owner in o.REPLAY_SEEDS.items():
        previous=checks.get(bv,{})
        if age(now,previous.get('checked_at'))<timedelta(days=7):continue
        row={'bvid':bv,'expected_owner':owner,'checked_at':stamp,'status':'unknown'}
        try:
            v=o.view(bv)
            rights=v.get('rights')
            actual=v.get('owner') or {}
            row.update(owner=actual.get('name'),owner_mid=actual.get('mid'),duration=v.get('duration'),title=v.get('title'))
            if not isinstance(rights,dict) or rights.get('no_reprint') or o.restricted(v) or o.restricted(rights) or v.get('redirect_url'):
                raise ValueError('rights_not_admitted')
            item=o.replay_record(bv,v)
            if not item:raise ValueError('not_explicit_full_game_or_owner')
            if not o.certified_team(item['owner_mid'],owner):raise ValueError('official_identity_unconfirmed')
            row['identity_verified']=True
            needed=3*len(o.parts_for(item))
            if needed>budget-used:
                row['status']='part_budget';results.append(row);continue
            used+=needed
            validated=verify_long_parts(item,needed,decode)
            frames=sum(p['frames'] for p in validated)
            kept[bv]={**item,'parts':validated,'frames':frames,'status':'decode_ok','checked_at':stamp,'identity_verified':True}
            row.update(status='long_media_sample_ok',frames=frames,seek_samples=needed)
        except Exception as exc:
            row['status']=error(exc);kept.pop(bv,None)
            if denied(exc):stopped=True
        checks[bv]=row
        results.append(row)
        if stopped or used>=budget:break
    items=sorted(kept.values(),key=lambda x:x['pubdate'],reverse=True)
    report={'checked_at':stamp,'status':'upstream_stopped' if stopped else 'ok' if items else 'no_verified_long_media',
        'checks':checks,'this_run':results,'verified_long_media':len(items),'complete_game_content_verified':0,
        'media_sample_budget_used':used,'note':'Title/metadata plus beginning, midpoint and near-end frame samples; not proof all basketball possessions are present. No restricted or no-reprint samples admitted.'}
    atomic(path,{'updated_at':stamp,'items':items})
    atomic(root/'data/replay-health.json',report)
    publish_configs(root,atomic,items)
    return used,stopped,{'status':report['status'],'verified_long_media':len(items),'media_sample_budget_used':used}
