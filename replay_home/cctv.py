# -*- coding: utf-8 -*-
"""CCTV long-game trial on the viewer's own network. Ordinary public URLs only.
No network activity at import, no URL/host rewriting, no media relay, no fallback
after access refusal. Candidate listing is not a claim of actual playback.
"""
import json,math,re,time
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit,urljoin,urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler,urlopen
from urllib.error import HTTPError,URLError

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:pass

INDEX='https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/index.json'
CATALOG='https://sports.cctv.com/nba/videos/'
API='https://vdn.apps.cntv.cn/api/getHttpVideoInfo.do'
HEADERS={'User-Agent':'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36','Referer':CATALOG}
PAGES={'sports.cctv.com','tv.cctv.com','sports.cctv.cn','tv.cctv.cn'}
DENIALS={401,403,412,429,451}
# CCTV/CNTV public origins and the documented official HLS CDN hostname.
# hls.cntv.cdn20.com was returned verbatim by CCTV's public metadata API
# for the 2026-11-28 Lakers/Spurs match (data/cctv-metadata-audit.json).
# This is origin recognition only, not a grant of playback permission.
# hls.cntv.lxdns.com was observed in the user's actual-device metadata
# selection error on 2026-11-28, and is documented in public CCTV HLS metadata examples.
CDN_EXACT={'hls.cntv.kcdnvip.com','hls.cntv.cdn20.com','hls.cntv.lxdns.com'}
CDN_SUFFIX=('cctv.com','cctv.cn','cntv.cn','cntv.com')
MIN_SECONDS=4200

def parsed(url):
    if not isinstance(url,str) or len(url)>8192 or any(c in url for c in '\r\n\t\\'):return None
    try:
        p=urlsplit(url)
        if p.scheme!='https' or p.port not in (None,443) or not p.hostname or p.username or p.password or p.fragment:return None
        return p
    except ValueError:return None

def official_page(url):
    p=parsed(url)
    return bool(p and p.hostname in PAGES and not p.query and re.fullmatch(r'/20\d{2}/\d{2}/\d{2}/VIDE[A-Za-z0-9]+\.shtml',p.path))

def metadata_origin(url):
    p=parsed(url)
    return official_page(url) or bool(p and p.hostname=='vdn.apps.cntv.cn' and p.path=='/api/getHttpVideoInfo.do')

def media_origin(url):
    p=parsed(url)
    if not p:return False
    host=p.hostname
    return host in CDN_EXACT or any(host==s or host.endswith('.'+s) for s in CDN_SUFFIX)

class SafeRedirect(HTTPRedirectHandler):
    def __init__(self,allow):self.allow=allow
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not self.allow(newurl):raise ValueError('redirect_origin_not_approved')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def read_text(url,allow,limit=8*1024*1024,with_final_url=False):
    if not allow(url):raise ValueError('origin_not_approved')
    with build_opener(SafeRedirect(allow)).open(Request(url,headers=HEADERS),timeout=12) as r:
        raw=r.read(limit+1)
        final=r.geturl()
    if not allow(final):raise ValueError('redirect_origin_not_approved')
    if len(raw)>limit:raise ValueError('response_too_large')
    text=raw.decode('utf-8-sig','replace')
    return (final,text) if with_final_url else text

def status(exc):
    if isinstance(exc,HTTPError):return 'http_'+str(exc.code)
    if isinstance(exc,TimeoutError):return 'timeout'
    if isinstance(exc,URLError):return 'network_error'
    if isinstance(exc,ValueError) and re.fullmatch(r'[a-z_]{1,60}',str(exc)):return str(exc)
    return 'unavailable'

def refused(exc):return isinstance(exc,HTTPError) and exc.code in DENIALS

def restricted(data):
    if not isinstance(data,dict):return False
    for k in ('drm','is_drm','premium','pay','requiresAuth','requiresSubscription','geoRestricted','isGeoRestricted','geoRestrictions','need_login','need_vip','area_limit'):
        if data.get(k):return True
    return False

def metadata_objects(data):
    if not isinstance(data,dict):return []
    payload=data.get('data') if isinstance(data.get('data'),dict) else {}
    return [obj for obj in (data,data.get('video'),payload,payload.get('video')) if isinstance(obj,dict)]

def duration(data):
    for obj in metadata_objects(data):
        if not isinstance(obj,dict):continue
        for k in ('totalLength','duration','total_length'):
            try:
                n=int(float(obj.get(k)))
                if 0<n<86400:return n
            except (TypeError,ValueError,OverflowError):pass
    return 0

def match_title(t):
    if not isinstance(t,str):return False
    return bool(re.match(r'^\[NBA\]',t,re.I) and re.search(r'VS|对阵',t,re.I) and re.search(r'NBA杯|常规赛|季后赛|总决赛|全明星|季前赛|全场回放|完整回放|全场录像',t) and not re.search(r'集锦|回顾|精彩|综述|高光|片段|采访|战报|速看|混剪|佳球',t))

def candidates(payload):
    if not isinstance(payload,dict) or not isinstance(payload.get('items'),list):return []
    out={}
    for x in payload['items']:
        if not isinstance(x,dict) or not official_page(x.get('url')) or not match_title(x.get('title')):continue
        n=x.get('duration');d=x.get('date')
        if type(n) is not int or not MIN_SECONDS<=n<=28800 or not isinstance(d,str) or not re.fullmatch(r'20\d{2}-\d{2}-\d{2}',d):continue
        out[x['url']]={'url':x['url'],'title':x['title'][:200],'duration':n,'date':d}
    return sorted(out.values(),key=lambda x:x['date'],reverse=True)

def hls_fields(data):
    return [('root' if i==0 else name,obj.get('hls_url')) for i,(name,obj) in enumerate(
        [('root',data),('video',data.get('video')),('data',data.get('data')),('data.video',(data.get('data') or {}).get('video') if isinstance(data.get('data'),dict) else None)])
        if isinstance(obj,dict) and 'hls_url' in obj]

def hls_description(value):
    # No path, signed query, credentials or complete URL in diagnostics.
    if not isinstance(value,str):return {'state':'invalid_type'}
    u=value.strip()
    if not u:return {'state':'empty'}
    try:
        p=urlsplit(u)
        host=p.hostname or ''
        if not re.fullmatch(r'[a-z0-9.-]{1,253}',host):host='unknown'
        scheme=p.scheme if p.scheme in ('https','http','') else 'other'
        ext='m3u8' if p.path.lower().endswith('.m3u8') else 'other'
        state='approved' if media_origin(u) and ext=='m3u8' else 'invalid_format' if ext!='m3u8' else 'origin_not_approved'
        return {'state':state,'scheme':scheme or 'relative','host':host,'format':ext,'has_query':bool(p.query),'had_outer_whitespace':u!=value}
    except ValueError:return {'state':'invalid_url'}

def hls_diagnostics(data):
    return [{'field':name,**hls_description(value)} for name,value in hls_fields(data)]

class HlsSelectionError(ValueError):
    def __init__(self,code,description):
        self.code=code;self.description=description
        super().__init__(code)

def choose_hls(data):
    fields=hls_fields(data)
    for name,value in fields:
        if isinstance(value,str):
            u=value.strip()
            if media_origin(u) and urlsplit(u).path.lower().endswith('.m3u8'):
                return u
    reports=hls_diagnostics(data)
    if not reports or all(x['state'] in ('empty','invalid_type') for x in reports):
        raise HlsSelectionError('hls_missing',{})
    # Explain the actual failed validation, without trying a different host or protocol.
    d=next((x for x in reports if x['state'] not in ('empty','invalid_type')),reports[0])
    code='hls_'+d['state']
    if d.get('scheme')=='http' and d.get('format')=='m3u8':code='hls_http_not_supported'
    raise HlsSelectionError(code,d)

def safe_origin_label(url):
    d=hls_description(url)
    return (d.get('scheme','')+' '+d.get('host','')).strip()

def manifest_origin_error(url):
    return HlsSelectionError('manifest_origin_not_approved',hls_description(url))

def diagnostic_label(exc):
    if isinstance(exc,HlsSelectionError):
        d=exc.description
        reason={'hls_missing':'未返回HLS地址','hls_http_not_supported':'返回HTTP地址，未获当前安全策略许可','hls_origin_not_approved':'CDN地址未核验','hls_invalid_format':'返回格式非M3U8','hls_invalid_url':'媒体地址无效','manifest_origin_not_approved':'清单分片或子清单来源未核验'}.get(exc.code,exc.code)
        return reason+('｜'+d.get('scheme','')+' '+d.get('host','') if d.get('host') else '')
    return status(exc)

def fetch_metadata(item):
    page=item['url']
    if not official_page(page):raise ValueError('invalid_page')
    html=read_text(page,metadata_origin)
    # If the original page explicitly says playback is not supported, do not proceed.
    if re.search(r'您所在的地区[，, ]*暂不支持播放该视频',html):raise ValueError('page_region_restricted')
    m=re.search(r'''(?:\b(?:var\s+)?(?:guid|pid)\s*=\s*|["'](?:guid|pid)["']\s*:\s*)["']([0-9a-fA-F]{32})["']''',html,re.I)
    if not m:raise ValueError('missing_guid')
    data=json.loads(read_text(API+'?'+urlencode({'pid':m.group(1)}),metadata_origin))
    if not isinstance(data,dict) or str(data.get('status'))!='001':raise ValueError('provider_metadata_unavailable')
    if any(restricted(x) for x in metadata_objects(data)):raise ValueError('provider_restricted')
    n=duration(data)
    if n<MIN_SECONDS or abs(n-item['duration'])>max(120,item['duration']*.10):raise ValueError('duration_changed_or_short')
    return data,n

def resolve(item):
    data,n=fetch_metadata(item)
    return choose_hls(data),n

def manifest(url,expected,fetch=None,include_segments=False):
    """Only clear, finite HLS VOD and an original provider variant; no segments
    are stored or forwarded. Return the actual selected manifest, not guessed URLs.
    """
    fetch=fetch or (lambda u:read_text(u,media_origin,with_final_url=True))
    if not media_origin(url):raise ValueError('origin_not_approved')
    current=url
    for depth in range(3):
        response=fetch(current)
        # Resolve relative media URIs against the final allowed manifest URL after redirects.
        if isinstance(response,tuple):
            current,body=response
            if not media_origin(current):raise manifest_origin_error(current)
        else:body=response
        lines=[s.strip() for s in body.splitlines() if s.strip()]
        if not lines or lines[0].lstrip('\ufeff')!='#EXTM3U':raise ValueError('not_hls')
        for line in lines:
            # No encrypted/DRM/session-key playlists, external audio, or arbitrary URI origins.
            if line.startswith(('#EXT-X-KEY:','#EXT-X-SESSION-KEY:')):
                if not re.search(r'(?:^|[:,])METHOD=NONE(?:,|$)',line):raise ValueError('encrypted_or_restricted_hls')
            if line.startswith('#EXT-X-MEDIA:') and 'URI=' in line:raise ValueError('external_media_not_validated')
            if 'URI=' in line:
                for m in re.finditer(r'URI="([^"]+)"',line):
                    if not media_origin(urljoin(current,m[1])):raise manifest_origin_error(urljoin(current,m[1]))
            if not line.startswith('#') and not media_origin(urljoin(current,line)):raise manifest_origin_error(urljoin(current,line))
        durations=[]
        for line in lines:
            if line.startswith('#EXTINF:'):
                try:n=float(line[8:].split(',',1)[0])
                except ValueError:raise ValueError('invalid_segment_duration')
                if not math.isfinite(n) or not 0<n<3600:raise ValueError('invalid_segment_duration')
                durations.append(n)
        if durations:
            if '#EXT-X-ENDLIST' not in lines:raise ValueError('not_finite_vod')
            count=sum(1 for s in lines if not s.startswith('#'))
            if count!=len(durations):raise ValueError('segment_count_mismatch')
            total=int(sum(durations))
            if total<MIN_SECONDS or abs(total-expected)>max(120,expected*.10):raise ValueError('manifest_duration_mismatch')
            result={'url':current,'duration':total,'segments':count}
            if include_segments:
                # Internal local diagnostic use only. Never include these URLs in a saved report.
                result['_segment_urls']=[urljoin(current,line) for line in lines if not line.startswith('#')]
                result['_simple_ts']=not any(line.startswith(('#EXT-X-MAP:','#EXT-X-BYTERANGE:','#EXT-X-GAP','#EXT-X-PART:')) for line in lines)
            return result
        variant=next((lines[i+1] for i,s in enumerate(lines[:-1]) if s.startswith('#EXT-X-STREAM-INF:') and not lines[i+1].startswith('#')),'')
        if not variant:raise ValueError('no_variant')
        current=urljoin(current,variant)
    raise ValueError('playlist_depth_limit')

def validate(item,include_segments=False):
    url,n=resolve(item)
    return manifest(url,n,include_segments=include_segments)

def card(item):
    title=re.sub(r'^\[NBA\]\s*','',item['title'])
    return {'vod_id':item['url'],'vod_name':title,'vod_pic':'','vod_remarks':item['date']+'｜%d:%02d'%(item['duration']//60,item['duration']%60)+'｜本地待验收'}

def page(rows,pg):
    try:p=max(1,int(pg))
    except (ValueError,TypeError):p=1
    return {'list':[card(x) for x in rows[(p-1)*24:p*24]],'page':p,'pagecount':max(1,(len(rows)+23)//24),'limit':24,'total':len(rows)}

class Spider(BaseSpider):
    def __init__(self):
        super().__init__();self.index_url=INDEX;self._items=[];self._ts=None;self._blocked=False
    def init(self,extend=''):
        try:
            cfg=json.loads(extend) if isinstance(extend,str) and extend else (extend or {})
            self.index_url=str(cfg.get('index_url') or INDEX)
        except (ValueError,TypeError,AttributeError):self.index_url=INDEX
    def getName(self):return '央视长时比赛｜本地验收'
    def getDependence(self):return []
    def items(self):
        if self._ts is None or time.monotonic()-self._ts>300:
            try:
                with urlopen(Request(self.index_url,headers={'User-Agent':'NBA-TVBox replay index'}),timeout=12) as r:b=r.read(2*1024*1024+1)
                if len(b)>2*1024*1024:raise ValueError('index_too_large')
                self._items=candidates(json.loads(b))
            except Exception:pass
            self._ts=time.monotonic()
        return self._items
    def homeContent(self,filter):return {'class':[{'type_id':'replay','type_name':'长时比赛候选（本地验收）'}]}
    def homeVideoContent(self):return page(self.items(),1)
    def categoryContent(self,tid,pg,filter,extend):return page(self.items(),pg)
    def searchContent(self,key,quick,pg='1'):
        return page([x for x in self.items() if all(k in (x['title']+' '+x['date']).lower() for k in str(key).lower().split())],pg)
    def detailContent(self,ids):
        out=[]
        for x in self.items():
            if x['url'] not in ids:continue
            c=card(x);c.update(vod_play_from='央视原始HLS（本地验收）',vod_play_url='本地验证并播放$'+x['url'],vod_content='此条为长时比赛候选，云端曾返回403。点击播放时在本机网络执行普通公开HLS点播检查。失败不跳网页、不代理媒体。')
            out.append(c)
        return {'list':out}
    def playerContent(self,flag,id,vipFlags):
        if self._blocked:return {'parse':0,'jx':0,'url':'','msg':'本次会话已遇上游拒绝，停止后续请求'}
        item=next((x for x in self.items() if x['url']==id),None)
        if not item:return {'parse':0,'jx':0,'url':'','msg':'未知录像候选'}
        try:
            result=validate(item)
            return {'parse':0,'jx':0,'url':result['url'],'format':'application/x-mpegURL','header':dict(HEADERS)}
        except Exception as exc:
            if refused(exc) or status(exc) in ('page_region_restricted','provider_restricted','encrypted_or_restricted_hls'):self._blocked=True
            return {'parse':0,'jx':0,'url':'','msg':'央视本地验收失败：'+diagnostic_label(exc)}
    def action(self,action):return {'msg':'本源无网页操作'}
    def isVideoFormat(self,url):return bool(media_origin(url) and urlsplit(url).path.lower().endswith('.m3u8'))
    def manualVideoCheck(self):return False
    def localProxy(self,param):return [404,'text/plain','Not supported']
    def destroy(self):self._items=[];self._ts=None
