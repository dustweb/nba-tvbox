"""One bounded public-source feasibility check. No account, signing or access bypass.

Bilibili: check a known NBA official public posting and normal anonymous MP4/FLV
response; do not store transient media URLs.
NBA Stats: use the public schedule, play-by-play and advertised event video.
No retries after access refusal. No guessed media URL or video persistence.
"""
import json,re,sys,time,shutil,subprocess
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
ROOT=Path(__file__).resolve().parents[1]
AGENT='NBA-TVBox/1.0 public-source feasibility check'
BV='BV1xyGc6LEkJ'
BILI='https://api.bilibili.com'
SCHEDULE='https://cdn.nba.com/static/json/staticData/scheduleLeagueV2_1.json'
STATS='https://stats.nba.com/stats/'
REF='https://www.bilibili.com/video/'+BV+'/'
DENIAL=(401,403,412,429)
TEAMS={'ATL':'老鹰','BOS':'凯尔特人','BKN':'篮网','CHA':'黄蜂','CHI':'公牛','CLE':'骑士','DAL':'独行侠','DEN':'掘金','DET':'活塞','GSW':'勇士','HOU':'火箭','IND':'步行者','LAC':'快船','LAL':'湖人','MEM':'灰熊','MIA':'热火','MIL':'雄鹿','MIN':'森林狼','NOP':'鹈鹕','NYK':'尼克斯','OKC':'雷霆','ORL':'魔术','PHI':'76人','PHX':'太阳','POR':'开拓者','SAC':'国王','SAS':'马刺','TOR':'猛龙','UTA':'爵士','WAS':'奇才'}

def code(exc):
    if isinstance(exc,HTTPError):return 'http_'+str(exc.code)
    if isinstance(exc,URLError):return 'network_error'
    if isinstance(exc,TimeoutError):return 'timeout'
    if isinstance(exc,json.JSONDecodeError):return 'invalid_json'
    return 'unavailable'

def https_host(url,hosts):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname in hosts and p.port in (None,443) and not p.username and not p.password and not p.fragment and not any(c in url for c in '\r\n')
    except (TypeError,ValueError):return False

class SafeRedirect(HTTPRedirectHandler):
    def __init__(self,allowed):self.allowed=allowed
    def redirect_request(self,req,fp,status,msg,headers,newurl):
        if not self.allowed(newurl):raise ValueError('Unapproved redirect')
        return super().redirect_request(req,fp,status,msg,headers,newurl)

def get_json(url,hosts,referer=None):
    allowed=lambda u:https_host(u,hosts)
    if not allowed(url):raise ValueError('Unapproved origin')
    headers={'User-Agent':AGENT,'Accept':'application/json'}
    if referer:headers['Referer']=referer
    with build_opener(SafeRedirect(allowed)).open(Request(url,headers=headers),timeout=12) as r:
        b=r.read(16*1024*1024+1)
        if len(b)>16*1024*1024:raise ValueError('Response too large')
        return json.loads(b.decode('utf-8-sig'))

def restricted(x):
    if not isinstance(x,dict):return True
    for k in ('premium','isPremium','requiresAuth','authRequired','drm','isGeoRestricted','geoRestricted','requiresSubscription','isSubscriptionRequired','pay','ugc_pay','is_upower_exclusive','is_upower_play','is_stein_gate','is_preview','is_drm','need_login','need_vip','area_limit'):
        if x.get(k):return True
    for k in ('geoRestrictions','geoRestriction','allowedCountries','blockedCountries','deviceRestrictions','timeRestrictions','territories'):
        if x.get(k):return True
    return False

def bili_media(u):
    try:
        p=urlsplit(u);host=p.hostname or ''
        return https_host(u,{host}) and (host.endswith('.bilivideo.com') or host.endswith('.bilivideo.cn') or host=='upos-hz-mirrorakam.akamaized.net') and p.path.lower().endswith(('.mp4','.flv'))
    except (TypeError,ValueError):return False

def media_description(u):
    # No paths, query values, signed URL or identifiers in the public report.
    try:
        p=urlsplit(u)
        suffix=Path(p.path).suffix.lower()
        return {'scheme':p.scheme,'host':p.hostname,'port':p.port,'extension':suffix if suffix in ('.mp4','.flv','.m4s','.m3u8') else 'other','has_query':bool(p.query),'accepted':bili_media(u)}
    except (TypeError,ValueError):return {'accepted':False}

def original_choices(part):
    if not isinstance(part,dict):return []
    backup=part.get('backup_url')
    if not isinstance(backup,list):backup=[]
    return list(dict.fromkeys(u for u in [part.get('url'),*backup[:5]] if isinstance(u,str) and u))

def nba_media(u):
    try:
        p=urlsplit(u)
        return https_host(u,{'videos.nba.com'}) and not p.query and p.path.startswith('/nba/pbp/media/') and p.path.lower().endswith('.mp4')
    except (TypeError,ValueError):return False

def probe_header(url,allowed,referer=None):
    if not allowed(url):return 'unapproved_media'
    headers={'User-Agent':AGENT,'Range':'bytes=0-4095'}
    if referer:headers['Referer']=referer
    with build_opener(SafeRedirect(allowed)).open(Request(url,headers=headers),timeout=12) as r:
        if r.status not in (200,206):return 'unexpected_response'
        b=r.read(4096)
        if len(b)>=12 and b[4:8]==b'ftyp':return 'mp4_header_ok'
        if b.startswith(b'FLV'):return 'flv_header_ok'
        return 'not_video_header'

def probe_bili():
    report={'sample_bvid':BV,'source':REF,'status':'not_checked','metadata':'not_checked','media':'not_checked'}
    try:
        data=get_json(BILI+'/x/web-interface/view?'+urlencode({'bvid':BV}),{'api.bilibili.com'},REF)
        if data.get('code')!=0:
            report['status']='api_code_'+str(data.get('code'));return report
        v=data.get('data') or {}
        owner=v.get('owner') or {}
        report['metadata']='ok'
        report['owner_name']=owner.get('name')
        report['duration']=v.get('duration')
        report['published_at']=v.get('pubdate')
        if owner.get('name')!='NBA':
            report['status']='unexpected_uploader';return report
        rights=v.get('rights')
        if not isinstance(rights,dict) or restricted(v) or restricted(rights) or v.get('redirect_url'):
            report['status']='restricted_or_unknown_rights';return report
        # Respect no-reprint restrictions conservatively, even though only original playback is tested.
        if rights.get('no_reprint') or v.get('is_upower_exclusive'):
            report['status']='reuse_not_confirmed';return report
        cid=v.get('cid')
        if not isinstance(cid,int) or cid<=0:
            report['status']='missing_cid';return report
        q={'bvid':BV,'cid':cid,'qn':16,'fnval':1,'fnver':0,'fourk':0}
        p=get_json(BILI+'/x/player/playurl?'+urlencode(q),{'api.bilibili.com'},REF)
        if p.get('code')!=0:
            report['status']='play_api_code_'+str(p.get('code'));return report
        media=p.get('data') or {}
        if restricted(media):
            report['status']='restricted_playback';return report
        durl=media.get('durl')
        if not isinstance(durl,list) or not durl:
            report['status']='no_public_combined_media';return report
        report['segments']=len(durl)
        choices=original_choices(durl[0])
        report['advertised_media']=[media_description(u) for u in choices]
        report['returned_format']=media.get('format') if isinstance(media.get('format'),str) else None
        u=next((u for u in choices if bili_media(u)),'')
        report['media']=probe_header(u,bili_media,REF) if u else 'unapproved_media'
        report['status']='anonymous_header_ok' if report['media'] in ('mp4_header_ok','flv_header_ok') else 'media_unverified'
        # Do not persist or publish the transient URL, and do not infer recent catalogue coverage.
    except Exception as exc:report['status']=code(exc)
    return report

def day(value):
    if not isinstance(value,str):return ''
    try:return datetime.fromisoformat(value.replace('Z','+00:00')).date().isoformat()
    except ValueError:
        for fmt in ('%m/%d/%Y %H:%M:%S','%m/%d/%Y'):
            try:return datetime.strptime(value,fmt).date().isoformat()
            except ValueError:pass
    return ''

def games(payload):
    rows=[];today=datetime.now(timezone.utc).date()
    for entry in (payload.get('leagueSchedule') or {}).get('gameDates',[]):
        for x in entry.get('games',[]):
            if str(x.get('gameStatus'))!='3':continue
            gid=str(x.get('gameId',''))
            d=day(x.get('gameDateEst') or x.get('gameTimeUTC') or entry.get('gameDate'))
            if not re.fullmatch(r'\d{10}',gid) or not d:continue
            if not timedelta(0)<=today-datetime.fromisoformat(d).date()<=timedelta(days=7):continue
            a=(x.get('awayTeam') or {}).get('teamTricode');b=(x.get('homeTeam') or {}).get('teamTricode')
            if a not in TEAMS or b not in TEAMS:continue
            rows.append({'game_id':gid,'date':d,'teams':[a,b]})
    return sorted(rows,key=lambda x:x['date'],reverse=True)

def plays(payload):
    rows=[]
    for x in (payload.get('game') or {}).get('actions',[]):
        if not isinstance(x,dict) or str(x.get('videoAvailable'))!='1':continue
        if not x.get('isFieldGoal') or str(x.get('shotResult','')).lower()!='made':continue
        ident=x.get('actionNumber')
        if not isinstance(ident,int) or not 0<ident<10000:continue
        t=str(x.get('subType','')).lower()
        kind='扣篮' if 'dunk' in t else '进球'
        if '3pt' in str(x.get('actionType','')).lower() or '3pt' in t:kind='三分'
        rows.append({'event_id':ident,'kind':kind,'priority':0 if kind=='扣篮' else 1 if kind=='三分' else 2})
    return sorted(rows,key=lambda x:x['priority'])

def assets(payload):
    if restricted(payload):return []
    rs=payload.get('resultSets') or {}
    if not isinstance(rs,dict) or restricted(rs):return []
    meta=rs.get('Meta') or {}
    if not isinstance(meta,dict) or restricted(meta):return []
    out=[]
    for row in meta.get('videoUrls',[]):
        if not isinstance(row,dict) or restricted(row):continue
        for k in ('lurl','murl','surl'):
            u=row.get(k)
            if nba_media(u):
                out.append(u);break
    return list(dict.fromkeys(out))

def decode(url):
    if not nba_media(url):return {'status':'unapproved_media','frames':0}
    if not shutil.which('ffmpeg'):return {'status':'ffmpeg_missing','frames':0}
    try:
        r=subprocess.run(['ffmpeg','-nostdin','-v','error','-rw_timeout','8000000','-protocol_whitelist','https,tls,tcp,crypto','-i',url,'-map','0:v:0','-frames:v','12','-progress','pipe:1','-f','null','-'],capture_output=True,text=True,timeout=25)
        n=max([int(s) for s in re.findall(r'^frame=\s*(\d+)',r.stdout,re.M)]+[0])
        return {'status':'decode_ok' if r.returncode==0 and n>0 else 'decode_failed','frames':n}
    except subprocess.TimeoutExpired:return {'status':'decode_timeout','frames':0}

def probe_stats():
    report={'status':'not_checked','completed_games':0,'samples':[],'decoded_count':0};verified=[]
    try:
        data=get_json(SCHEDULE,{'cdn.nba.com'})
        rows=games(data);report['completed_games']=len(rows)
        if not rows:
            report['status']='no_recent_completed_games';return report,verified
        # At most two games, two selected made-shot events each; stop at the first denial.
        for game in rows[:2]:
            gid=game['game_id']
            pbp=get_json(STATS+'playbyplayv3?'+urlencode({'GameID':gid,'StartPeriod':0,'EndPeriod':0}),{'stats.nba.com'})
            candidates=plays(pbp)
            report['samples'].append({'game_id':gid,'date':game['date'],'candidate_count':len(candidates)})
            for e in candidates[:2]:
                event=e['event_id']
                api=STATS+'videoeventsasset?'+urlencode({'GameID':gid,'GameEventID':event})
                payload=get_json(api,{'stats.nba.com'})
                urls=assets(payload)
                result={'game_id':gid,'event_id':event,'status':'no_unrestricted_media'}
                if urls:
                    status=probe_header(urls[0],nba_media)
                    result['status']=status
                    if status=='mp4_header_ok':
                        result.update(decode(urls[0]))
                        if result['status']=='decode_ok':
                            title=' / '.join(TEAMS[t] for t in game['teams'])+'｜'+e['kind']+'回合'
                            verified.append({'id':gid+'-'+str(event),'title':title,'date':game['date'],'url':urls[0],'source':api,'frames':result['frames'],'status':'decode_ok'})
                report['samples'].append(result)
                time.sleep(.5)
        report['status']='ok' if verified else 'no_verified_media'
    except Exception as exc:
        report['status']=code(exc)
    report['decoded_count']=len(verified)
    return report,verified

def main():
    bili=probe_bili()
    if '--bili-only' in sys.argv:
        previous=json.loads((ROOT/'data/upstream-health.json').read_text(encoding='utf-8'))
        stats=previous.get('nba_stats',{'status':'not_checked','decoded_count':0})
        verified=json.loads((ROOT/'data/stats-plays.json').read_text(encoding='utf-8')).get('items',[])
    else:
        stats,verified=probe_stats()
    stamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
    for item in verified:item['checked_at']=stamp
    report={'checked_at':stamp,'bilibili':bili,'nba_stats':stats,'note':'Single public-source feasibility run. No transient Bilibili URLs. Stats clips are individual plays, not full games.'}
    path=ROOT/'data/upstream-health.json'
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'data/stats-plays.json').write_text(json.dumps({'updated_at':stamp,'items':verified},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
