# -*- coding: utf-8 -*-
"""ESPN public NBA highlights: verified, unmodified MP4 only; never web navigation."""
import json
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider: pass

DEFAULT_INDEX='https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/espn.json'
API='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
MEDIA_HOSTS={'espnmedia-cdn.akamaized.net','a.espncdn.com','media.video-cdn.espn.com'}
HEADERS={'User-Agent':'NBA-TVBox/1.0 (public video metadata)','Accept':'*/*'}
PAGE=24
TEAMS={
 'ATL':'老鹰','BOS':'凯尔特人','BKN':'篮网','CHA':'黄蜂','CHI':'公牛','CLE':'骑士',
 'DAL':'独行侠','DEN':'掘金','DET':'活塞','GSW':'勇士','HOU':'火箭','IND':'步行者',
 'LAC':'快船','LAL':'湖人','MEM':'灰熊','MIA':'热火','MIL':'雄鹿','MIN':'森林狼',
 'NO':'鹈鹕','NY':'尼克斯','OKC':'雷霆','ORL':'魔术','PHI':'76人','PHX':'太阳',
 'POR':'开拓者','SAC':'国王','SA':'马刺','TOR':'猛龙','UTAH':'爵士','WSH':'奇才',
 'NOP':'鹈鹕','NYK':'尼克斯','SAS':'马刺','UTA':'爵士','WAS':'奇才'}
CLASSES=[('recap','比赛集锦'),('clip','球星与比赛片段'),('all','全部集锦')]


def valid_media(url):
    if not isinstance(url,str) or len(url)>1000 or any(c in url for c in '\r\n'): return False
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname in MEDIA_HOSTS and p.port in (None,443) and not p.username and not p.password and not p.query and not p.fragment and p.path.lower().endswith('.mp4')
    except ValueError: return False


class SafeRedirect(HTTPRedirectHandler):
    def __init__(self,allowed):
        self.allowed=allowed
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not self.allowed(newurl): raise ValueError('Redirect outside allowed public origin')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def api_url(url):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname=='site.api.espn.com' and p.port in (None,443) and not p.username and not p.password and p.path in (urlsplit(API+'scoreboard').path,urlsplit(API+'summary').path)
    except ValueError: return False


def get_json(url,api=False):
    if api and not api_url(url): raise ValueError('Unexpected API URL')
    opener=build_opener(SafeRedirect(api_url)) if api else build_opener()
    with opener.open(Request(url,headers=HEADERS),timeout=12) as r:
        raw=r.read(8*1024*1024+1)
        if len(raw)>8*1024*1024: raise ValueError('Response too large')
        return json.loads(raw.decode('utf-8-sig'))


def mp4_header(url):
    """Request only the first 4096 bytes; check ISO BMFF signature, not a full decode."""
    if not valid_media(url): raise ValueError('Not a public MP4 URL')
    req=Request(url,headers={**HEADERS,'Range':'bytes=0-4095'})
    with build_opener(SafeRedirect(valid_media)).open(req,timeout=12) as r:
        if r.status not in (200,206): return False
        mime=r.headers.get_content_type()
        if mime not in ('video/mp4','application/octet-stream','video/quicktime'): return False
        b=r.read(4096)
        return len(b)>=12 and b[4:8]==b'ftyp'


def unrestricted(video):
    # Decline entries declaring authentication, DRM, premium, or territory restrictions.
    for key in ('premium','isPremium','requiresAuth','authRequired','authenticated','drm','isGeoRestricted','geoRestricted','requiresSubscription','isSubscriptionRequired'):
        if video.get(key): return False
    for key in ('allowedCountries','blockedCountries','geoRestrictions','geoRestriction','territories'):
        value=video.get(key)
        if isinstance(value,dict):
            if any(value.values()): return False
        elif value: return False
    return True


def date_value(value):
    try: return datetime.fromisoformat(str(value).replace('Z','+00:00')).astimezone(timezone.utc)
    except (ValueError,TypeError): return None


def completed_events(payload):
    events=[]
    for x in payload.get('events',[]):
        if not isinstance(x,dict): continue
        ident=str(x.get('id','')); status=x.get('status',{}).get('type',{})
        if not re.fullmatch(r'\d{5,15}',ident) or status.get('completed') is not True: continue
        d=date_value(x.get('date'))
        if not d: continue
        teams=[]
        comps=x.get('competitions') or []
        for c in (comps[0].get('competitors',[]) if comps else []):
            t=c.get('team') or {}; ab=str(t.get('abbreviation','')).upper()
            if ab in TEAMS and ab not in teams: teams.append(ab)
        if len(teams)!=2: continue
        events.append({'event_id':ident,'date':d.date().isoformat(),'teams':teams})
    return sorted(events,key=lambda e:e['date'],reverse=True)


def candidates(event,payload,diagnostics=None):
    # Diagnostics expose field names and rejection counts only, not media or auth data.
    counts=diagnostics if diagnostics is not None else {}
    def count(key):
        counts[key]=counts.get(key,0)+1
    out=[]
    if not isinstance(payload,dict):
        count('summary_not_object');return out
    videos=payload.get('videos')
    if not isinstance(videos,list):
        count('videos_missing_or_not_list');return out
    if not videos:count('videos_empty')
    for v in videos:
        count('videos_seen')
        if not isinstance(v,dict):
            count('video_not_object');continue
        if not unrestricted(v):
            count('explicit_access_restriction');continue
        ident=str(v.get('id','')); headline=v.get('headline') or ''
        if not re.fullmatch(r'\d{5,15}',ident) or not isinstance(headline,str) or not headline:
            count('missing_id_or_title');continue
        try: duration=int(v.get('duration',0))
        except (TypeError,ValueError):
            count('invalid_duration');continue
        # This site is for short highlights, never full games or live streams.
        if not 5<=duration<=1800:
            count('duration_outside_short_clip_range');continue
        published=date_value(v.get('originalPublishDate') or v.get('lastModified'))
        expiry=date_value(v.get('expirationDate') or v.get('expires'))
        if expiry and expiry<=datetime.now(timezone.utc):
            count('expired');continue
        if published and abs((published.date()-datetime.fromisoformat(event['date']).date()).days)>3:
            count('outside_event_date_window');continue
        links=v.get('links') or {}
        source=links.get('source') if isinstance(links,dict) else None
        if not isinstance(source,dict):
            count('missing_source');continue
        hd=source.get('HD') or {}
        urls=[hd.get('href') if isinstance(hd,dict) else None,source.get('href')]
        media=next((u for u in urls if valid_media(u)),None)
        if not media:
            count('no_unrestricted_https_mp4');continue
        count('accepted_candidate')
        kind='recap' if re.search(r'\b(?:game highlights|game recap|full highlights|full game highlights)\b',headline,re.I) else 'clip'
        out.append({'id':ident,'event_id':event['event_id'],'date':event['date'],'teams':event['teams'],
                    'title':headline[:240],'kind':kind,'duration':duration,'url':media,
                    'source':API+'summary?event='+event['event_id'],'expires':expiry.isoformat() if expiry else ''})
    return sorted(out,key=lambda x:(x['kind']!='recap',-x['duration']))


def verified(item,now=None):
    if not isinstance(item,dict) or item.get('probe')!='mp4_header_ok' or not valid_media(item.get('url')): return False
    if not re.fullmatch(r'\d{5,15}',str(item.get('id',''))) or not isinstance(item.get('title'),str): return False
    if item.get('kind') not in ('recap','clip') or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',str(item.get('date',''))): return False
    if not isinstance(item.get('teams'),list) or len(item['teams'])!=2 or not all(t in TEAMS for t in item['teams']): return False
    if not isinstance(item.get('duration'),int) or not 5<=item['duration']<=1800: return False
    t=date_value(item.get('checked_at')); now=now or datetime.now(timezone.utc)
    if not t or not timedelta(0)<=now-t<=timedelta(hours=72): return False
    expiry=date_value(item.get('expires'))
    return not expiry or expiry>now


def title(item):
    return ' / '.join(TEAMS[t] for t in item['teams'])+'｜'+('比赛集锦' if item['kind']=='recap' else '比赛片段')


def card(item):
    n=item['duration']
    return {'vod_id':item['id'],'vod_name':title(item),'vod_pic':'','vod_remarks':item['date']+'｜%d:%02d'%(n//60,n%60)+'｜ESPN'}


def match(item,key='',tid='all'):
    if tid!='all' and item['kind']!=tid: return False
    hay=' '.join([item['title'],title(item),item['date'],'NBA ESPN',*item['teams']]).lower()
    return all(q in hay for q in str(key).lower().split())


def paged(items,pg):
    try:p=max(1,int(pg))
    except (TypeError,ValueError):p=1
    return {'list':[card(x) for x in items[(p-1)*PAGE:p*PAGE]],'page':p,'pagecount':max(1,(len(items)+PAGE-1)//PAGE),'limit':PAGE,'total':len(items)}


class Spider(BaseSpider):
    def __init__(self):
        super().__init__();self.index_url=DEFAULT_INDEX;self._items=[];self._ts=None
    def init(self,extend=''):
        try:
            cfg=json.loads(extend) if isinstance(extend,str) else (extend or {})
            self.index_url=str(cfg.get('index_url') or DEFAULT_INDEX)
        except (ValueError,TypeError,AttributeError): self.index_url=DEFAULT_INDEX
    def getName(self): return 'ESPN近期比赛集锦'
    def getDependence(self):return []
    def items(self):
        if self._ts is None or time.monotonic()-self._ts>=300:
            try:
                data=get_json(self.index_url)
                self._items=[x for x in data.get('items',[]) if verified(x)]
                self._ts=time.monotonic()
            except Exception:
                self._ts=time.monotonic()
        return [x for x in self._items if verified(x)]
    def homeContent(self,filter):return {'class':[{'type_id':k,'type_name':v} for k,v in CLASSES]}
    def homeVideoContent(self):return paged(self.items(),1)
    def categoryContent(self,tid,pg,filter,extend):return paged([x for x in self.items() if match(x,tid=tid)],pg)
    def searchContent(self,key,quick,pg='1'):return paged([x for x in self.items() if match(x,key=key)],pg)
    def detailContent(self,ids):
        result=[]
        for item in self.items():
            if item['id'] not in ids:continue
            c=card(item);c.update({'vod_play_from':'ESPN原始MP4','vod_play_url':'播放$'+item['id'],'vod_content':'ESPN公开短视频（非完整录像）。原始媒体已通过MP4文件头检查；实际网络及播放权限以平台为准。'})
            result.append(c)
        return {'list':result}
    def playerContent(self,flag,id,vipFlags):
        item=next((x for x in self.items() if x['id']==id),None)
        if not item:return {'parse':0,'jx':0,'url':'','msg':'视频不在近期已验证目录或验证已过期'}
        return {'parse':0,'jx':0,'url':item['url'],'format':'video/mp4'}
    def action(self,action):return {'msg':'本源仅使用原生播放器'}
    def isVideoFormat(self,url):return valid_media(url)
    def manualVideoCheck(self):return False
    def localProxy(self,param):return [404,'text/plain','Not supported']
    def destroy(self):self._items=[]
