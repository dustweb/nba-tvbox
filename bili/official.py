# -*- coding: utf-8 -*-
"""NBA official Bilibili public uploads. Anonymous ordinary-quality playback.
Never stores temporary video URLs or requests credentials, VIP or DRM streams.
"""
import json,re,time
from datetime import datetime,timezone,timedelta
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError
try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:pass

SAMPLE='BV1xyGc6LEkJ'
OFFICIAL_MID=1744580599
MAX_PARTS=6
# Exact publicly indexed team postings; no arbitrary uploader or BV admission.
REPLAY_SEEDS={'BV1GT7h6DEFB':'多伦多猛龙','BV1YpKU6VE8x':'费城76人'}
REPLAY_INDEX='https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/bili-replays.json'
API='https://api.bilibili.com'
DEFAULT_INDEX='https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/bili-nba.json'
AGENT='NBA-TVBox/1.0 public NBA viewer'
TEAMS=['老鹰','凯尔特人','篮网','黄蜂','公牛','骑士','独行侠','掘金','活塞','勇士','火箭','步行者','快船','湖人','灰熊','热火','雄鹿','森林狼','鹈鹕','尼克斯','雷霆','魔术','76人','太阳','开拓者','国王','马刺','猛龙','爵士','奇才']
CLASSES=[('recent','近30天官方视频'),('game','比赛集锦候选'),('fragment','单场比赛片段'),('replay','长时比赛回放候选'),('top','十佳球与五佳球'),('highlight','球星及其他集锦'),('all','全部公开NBA视频')]

class ApiError(Exception):
    def __init__(self,code):
        self.code=code
        super().__init__('api_code_'+str(code))

def valid_bv(x):return isinstance(x,str) and bool(re.fullmatch(r'BV[0-9A-Za-z]{10}',x))
def page_url(bvid):
    if not valid_bv(bvid):raise ValueError('invalid_bvid')
    return 'https://www.bilibili.com/video/'+bvid+'/'

def url_ok(u,media=False):
    if not isinstance(u,str) or len(u)>4000 or any(c in u for c in '\r\n'):return False
    try:
        p=urlsplit(u);host=p.hostname or ''
        if p.scheme!='https' or p.port not in (None,443) or p.username or p.password or p.fragment:return False
        if not media:return host=='api.bilibili.com'
        host_ok=host.endswith('.bilivideo.com') or host.endswith('.bilivideo.cn') or host=='upos-hz-mirrorakam.akamaized.net'
        return host_ok and p.path.lower().endswith('.mp4')
    except ValueError:return False

class SafeRedirect(HTTPRedirectHandler):
    def __init__(self,validator):self.validator=validator
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not self.validator(newurl):raise ValueError('redirect_origin_rejected')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def headers(bvid):
    return {'User-Agent':AGENT,'Referer':page_url(bvid)}

def request(path,params,referer):
    u=API+path+'?'+urlencode(params)
    with build_opener(SafeRedirect(url_ok)).open(Request(u,headers={'User-Agent':AGENT,'Referer':referer,'Accept':'application/json'}),timeout=12) as r:
        b=r.read(4*1024*1024+1)
    if len(b)>4*1024*1024:raise ValueError('response_too_large')
    data=json.loads(b)
    if data.get('code')!=0:raise ApiError(data.get('code'))
    return data.get('data') or {}

def view(bvid):
    return request('/x/web-interface/view',{'bvid':bvid},page_url(bvid))

def restricted(x):
    if not isinstance(x,dict):return True
    for k in ('premium','isPremium','requiresAuth','authRequired','drm','is_drm','isGeoRestricted','geoRestricted','requiresSubscription','isSubscriptionRequired','pay','ugc_pay','is_upower_exclusive','is_upower_play','is_stein_gate','is_preview','need_login','need_vip','area_limit'):
        if x.get(k):return True
    for k in ('geoRestrictions','geoRestriction','allowedCountries','blockedCountries','deviceRestrictions','timeRestrictions','territories'):
        if x.get(k):return True
    return False

def classify(title,duration):
    title=str(title or '')
    n=duration if isinstance(duration,int) else 0
    if re.search(r'十佳球|五佳球|10佳球|5佳球|TOP\s*10|TOP\s*5',title,re.I):return 'top'
    if n>=4200 and re.search(r'全场|整场|完整|经典比赛|经典回放|比赛回放',title) and not re.search(r'集锦|高光|速看|解说|混剪',title):return 'replay'
    teams=[t for t in TEAMS if t in title]
    if 60<=n<=1800 and len(teams)>=2:
        if re.search(r'全场集锦|比赛集锦|赛事集锦|比赛回顾|赛事回顾|全场回顾',title) and not re.search(r'个人|单节|名场面|慢镜|绝杀片段|单回合',title):return 'game'
        if re.search(r'集锦|回顾|战胜|逆转|绝杀|力克|大胜|险胜|VS|对阵|击败',title,re.I):return 'fragment'
    if n<=1800 and re.search(r'集锦|回顾|高光|精彩|名场面|盘点|合集|瞬间|扣篮|隔扣|三分|NBA|比赛',title,re.I):return 'highlight'
    return 'other'

def normalized_parts(pages,cid,duration):
    """Only bounded, ordered ordinary pages. Do not assemble separate media files."""
    if type(cid) is not int or cid<=0 or type(duration) is not int or not 5<=duration<=14400:return None
    if pages is None:return [{'page':1,'cid':cid,'duration':duration}]
    if not isinstance(pages,list) or not 1<=len(pages)<=MAX_PARTS:return None
    out=[];seen=set()
    for i,p in enumerate(pages,1):
        if not isinstance(p,dict) or restricted(p):return None
        c=p.get('cid');d=p.get('duration',duration if len(pages)==1 else None)
        if type(c) is not int or c<=0 or c in seen or type(d) is not int or not 5<=d<=14400:return None
        if p.get('page',i)!=i:return None
        seen.add(c);out.append({'page':i,'cid':c,'duration':d})
    if out[0]['cid']!=cid or abs(sum(x['duration'] for x in out)-duration)>max(5,int(duration*.05)):return None
    return out

def parts_for(item):
    if 'parts' not in item:
        return normalized_parts(None,item.get('cid'),item.get('duration')) or []
    if not isinstance(item['parts'],list):return []
    return normalized_parts(item['parts'],item.get('cid'),item.get('duration')) or []

def part_signature(item):
    return [(p['page'],p['cid'],p['duration']) for p in parts_for(item)]

def record(bvid,v,owner_mid=None,owner_name='NBA'):
    if not valid_bv(bvid) or not isinstance(v,dict):return None
    if v.get('bvid') not in (None,bvid):return None
    owner=v.get('owner') or {}
    if not isinstance(owner,dict):return None
    mid=owner.get('mid')
    if owner.get('name')!=owner_name or not isinstance(mid,int) or mid<=0:return None
    if owner_mid is not None and mid!=owner_mid:return None
    rights=v.get('rights')
    if not isinstance(rights,dict) or restricted(v) or restricted(rights) or rights.get('no_reprint') or v.get('redirect_url'):return None
    pages=v.get('pages')
    cid=v.get('cid');title=v.get('title');duration=v.get('duration');pubdate=v.get('pubdate')
    if not isinstance(cid,int) or cid<=0 or not isinstance(duration,int) or not 5<=duration<=14400 or not isinstance(title,str) or not title or not isinstance(pubdate,int):return None
    try:d=datetime.fromtimestamp(pubdate,timezone.utc).date().isoformat()
    except (ValueError,OverflowError,OSError):return None
    parts=normalized_parts(pages,cid,duration)
    if not parts:return None
    kind=classify(title,duration)
    return {'id':bvid,'bvid':bvid,'cid':cid,'owner_mid':mid,'title':title[:200],'date':d,'pubdate':pubdate,'duration':duration,'kind':kind,'source':page_url(bvid),'parts':parts}

def replay_record(bvid,v,mid=None):
    owner=REPLAY_SEEDS.get(bvid)
    if not owner:return None
    x=record(bvid,v,mid,owner_name=owner)
    if not x or x['kind']!='replay':return None
    # Require an explicit full-game title, not duration alone.
    if not re.search(r'全场回放|整场回放|完整比赛|经典回放|全场录像|整场录像',x['title']):return None
    return {**x,'owner_name':owner}

def certified_team(mid,name):
    # Ordinary public user-card response. A matching name alone is not identity proof.
    if type(mid) is not int or mid<=0 or name not in REPLAY_SEEDS.values():return False
    data=request('/x/web-interface/card',{'mid':mid},'https://space.bilibili.com/'+str(mid)+'/')
    card=data.get('card') or {}
    verify=card.get('official_verify') or {}
    desc=verify.get('desc') or ''
    return str(card.get('mid'))==str(mid) and card.get('name')==name and verify.get('type')==1 and isinstance(desc,str) and ('NBA' in desc.upper() or name in desc) and bool(re.search(r'官方|球队|俱乐部|机构认证',desc))

def replay_index(data,now=None):
    if not isinstance(data,dict) or not isinstance(data.get('items'),list):return []
    rows={}
    for x in data['items']:
        if not verified(x,now) or x.get('owner_name')!=REPLAY_SEEDS.get(x.get('bvid')):continue
        if x.get('bvid') not in REPLAY_SEEDS or x.get('identity_verified') is not True or x.get('kind')!='replay':continue
        if not re.search(r'全场回放|整场回放|完整比赛|经典回放|全场录像|整场录像',x['title']) or classify(x['title'],x['duration'])!='replay':continue
        parts=x.get('parts')
        if not isinstance(parts,list) or any(not isinstance(p,dict) or p.get('seek_samples')!=3 for p in parts):continue
        rows[x['bvid']]=x
    return sorted(rows.values(),key=lambda x:x['pubdate'],reverse=True)

def original_media(bvid,item):
    data=request('/x/player/playurl',{'bvid':bvid,'cid':item['cid'],'qn':16,'fnval':1,'fnver':0,'fourk':0},page_url(bvid))
    if restricted(data):raise ValueError('restricted_playback')
    if str(data.get('format','')).lower()!='mp4':raise ValueError('no_combined_mp4')
    parts=data.get('durl')
    if not isinstance(parts,list) or len(parts)!=1 or not isinstance(parts[0],dict):raise ValueError('multipart_or_missing_media')
    part=parts[0]
    length=part.get('length') or data.get('timelength')
    if isinstance(length,(int,float)) and length<item['duration']*1000*0.90:raise ValueError('partial_media')
    backups=part.get('backup_url')
    if not isinstance(backups,list):backups=[]
    # Only original addresses returned for this same video. Never replace a host or signature.
    u=next((x for x in [part.get('url'),*backups[:5]] if url_ok(x,True)),None)
    if not u:raise ValueError('unapproved_media')
    return u

def check_header(url,bvid):
    if not url_ok(url,True):return False
    h={**headers(bvid),'Range':'bytes=0-4095'}
    with build_opener(SafeRedirect(lambda u:url_ok(u,True))).open(Request(url,headers=h),timeout=12) as r:
        if r.status not in (200,206):return False
        b=r.read(4096)
        return len(b)>=12 and b[4:8]==b'ftyp'

def archive_records(archives):
    out={}
    for a in archives or []:
        if not isinstance(a,dict) or restricted(a):continue
        bv=a.get('bvid');published=a.get('pubdate') or a.get('ctime')
        if not valid_bv(bv) or not isinstance(published,int):continue
        title=a.get('title') if isinstance(a.get('title'),str) else ''
        duration=a.get('duration')
        if not isinstance(duration,int):duration=0
        out[bv]={'bvid':bv,'pubdate':published,'title':title[:200],'duration':duration,'kind':classify(title,duration)}
    return out

def collection_groups(mid,payload):
    listing=payload.get('items_lists') or {}
    groups=[]
    for group_type,id_key in [('seasons_list','season_id'),('series_list','series_id')]:
        for group in (listing.get(group_type) or [])[:24]:
            if not isinstance(group,dict):continue
            meta=group.get('meta') or {}
            if meta.get('mid') not in (None,mid):continue
            groups.append({'type':group_type,'id':meta.get(id_key),'name':str(meta.get('name') or '')[:120],'total':meta.get('total',0),'archives':group.get('archives') or []})
    return groups

def collection_records(mid,payload):
    out={}
    for group in collection_groups(mid,payload):
        out.update(archive_records(group['archives']))
    return out

def collection_candidates(mid,payload):
    records=collection_records(mid,payload)
    return sorted(records,key=lambda b:records[b]['pubdate'],reverse=True)

def collection_list(mid,page=1):
    return request('/x/polymer/web-space/seasons_series_list',{'mid':mid,'page_num':page,'page_size':12},'https://space.bilibili.com/'+str(mid)+'/')

def collection_archive(mid,group,page=1):
    ident=group['id']
    if not isinstance(ident,int) or ident<=0:raise ValueError('invalid_collection_id')
    ref='https://space.bilibili.com/'+str(mid)+'/'
    if group['type']=='seasons_list':
        return request('/x/polymer/web-space/seasons_archives_list',{'mid':mid,'season_id':ident,'page_num':page,'page_size':20,'sort_reverse':'false'},ref)
    if group['type']=='series_list':
        return request('/x/series/archives',{'mid':mid,'series_id':ident,'pn':page,'ps':20,'only_normal':'true','sort':'desc'},ref)
    raise ValueError('invalid_collection_type')

def verified(x,now=None):
    if not isinstance(x,dict) or x.get('status')!='decode_ok' or not isinstance(x.get('frames'),int) or x['frames']<1:return False
    if not valid_bv(x.get('bvid')) or x.get('id')!=x['bvid'] or x.get('source')!=page_url(x['bvid']):return False
    if not isinstance(x.get('pubdate'),int):return False
    if not isinstance(x.get('title'),str) or not isinstance(x.get('owner_mid'),int) or x['owner_mid']<=0 or not isinstance(x.get('cid'),int) or x['cid']<=0:return False
    if not isinstance(x.get('duration'),int) or not 5<=x['duration']<=14400 or x.get('kind') not in ('highlight','replay','other','game','top','fragment'):return False
    parts=parts_for(x)
    if not parts:return False
    if 'parts' in x:
        if any(type(p.get('frames')) is not int or p['frames']<1 for p in x['parts']):return False
    try:
        stamp=datetime.fromisoformat(x['checked_at'].replace('Z','+00:00'))
        d=datetime.fromisoformat(x['date']).date()
        return timedelta(0)<=(now or datetime.now(timezone.utc))-stamp<=timedelta(days=14)
    except (KeyError,TypeError,ValueError,AttributeError):return False

def public_index(data,now=None):
    if not isinstance(data,dict) or data.get('owner_mid')!=OFFICIAL_MID:return []
    rows=data.get('items')
    if not isinstance(rows,list):return []
    result={}
    for x in rows:
        if verified(x,now) and x['owner_mid']==OFFICIAL_MID:
            old=result.get(x['bvid'])
            if old is None or x['checked_at']>old['checked_at']:result[x['bvid']]=x
    return sorted(result.values(),key=lambda x:x['pubdate'],reverse=True)

def recent(x):
    try:return timedelta(0)<=datetime.now(timezone.utc).date()-datetime.fromisoformat(x['date']).date()<=timedelta(days=30)
    except (KeyError,TypeError,ValueError):return False

def selected(x,tid):
    if tid=='all':return True
    if tid=='recent':return recent(x)
    kind=classify(x.get('title'),x.get('duration'))
    return kind==tid

TEAM_CODES='ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS'.split()
TEAM_EXTRA={'DAL':['小牛','mavericks','mavs'],'GSW':['warriors','金州'],'LAL':['lakers'],'LAC':['clippers'],'HOU':['rockets','休斯顿'],'BOS':['celtics','绿军'],'SAS':['spurs'],'OKC':['thunder'],'NYK':['knicks'],'PHI':['sixers','76ers'],'CLE':['cavaliers','cavs']}
TEAM_EN='hawks celtics nets hornets bulls cavaliers mavericks nuggets pistons warriors rockets pacers clippers lakers grizzlies heat bucks timberwolves pelicans knicks thunder magic 76ers suns blazers kings spurs raptors jazz wizards'.split()
TEAM_ROWS=list(zip(TEAM_CODES,TEAMS,TEAM_EN))

def team_matches(title,code):
    name=next(((n,e) for c,n,e in TEAM_ROWS if c==code),None)
    if not name:return False
    t=str(title).lower()
    for alias in [name[0],name[1],code,*TEAM_EXTRA.get(code,[])]:
        a=alias.lower()
        if re.search(r'(?<![a-z0-9])'+re.escape(a)+r'(?![a-z0-9])',t) if a.isascii() else a in t:return True
    return False

def filter_rows():
    y=datetime.now(timezone.utc).year
    return [
      {'key':'team','name':'球队（标题匹配）','value':[{'n':'全部','v':''}]+[{'n':n,'v':c} for c,n,e in TEAM_ROWS]},
      {'key':'days','name':'投稿时间','value':[{'n':'全部','v':''}]+[{'n':'近%d天'%d,'v':str(d)} for d in (7,30,90,365)]},
      {'key':'year','name':'投稿年份','value':[{'n':'全部','v':''}]+[{'n':str(a),'v':str(a)} for a in range(y,max(1999,y-4),-1)]},
      {'key':'season','name':'标题明确赛季','value':[{'n':'全部','v':''}]+[{'n':str(a)+'-'+str(a+1)[-2:],'v':str(a)+'-'+str(a+1)} for a in range(y,y-11,-1)]}
    ]

def filter_match(item,extend=None):
    opts=extend if isinstance(extend,dict) else {}
    team=opts.get('team','')
    if team and not team_matches(item.get('title',''),team):return False
    try:d=datetime.fromisoformat(item.get('date','')).date()
    except (TypeError,ValueError):return False
    days=opts.get('days','')
    if days in ('7','30','90','365') and not timedelta(0)<=datetime.now(timezone.utc).date()-d<=timedelta(days=int(days)):return False
    year=opts.get('year','')
    if year and str(d.year)!=str(year):return False
    season=opts.get('season','')
    if season:
        m=re.fullmatch(r'(20\d{2})-(20\d{2})',str(season))
        if not m or int(m[2])!=int(m[1])+1:return False
        # Never infer a game season from an upload date.
        if not re.search(r'(?<!\d)'+m[1]+r'\s*[-–—/／]\s*(?:'+m[2]+'|'+m[2][-2:]+r')(?!\d)',item.get('title','')):return False
    return True

def episode_id(bvid,page=1):
    if not valid_bv(bvid) or type(page) is not int or not 1<=page<=MAX_PARTS:raise ValueError('invalid_episode')
    return bvid if page==1 else bvid+'|p|'+str(page)

def parse_episode(value):
    if valid_bv(value):return value,1
    if not isinstance(value,str):raise ValueError('invalid_episode')
    bits=value.split('|')
    if len(bits)!=3 or bits[1]!='p' or not valid_bv(bits[0]) or not re.fullmatch(r'[1-6]',bits[2]):raise ValueError('invalid_episode')
    return bits[0],int(bits[2])

def episode_playlist(item):
    parts=parts_for(item)
    return '#'.join(('播放' if len(parts)==1 else '第%d/%d集'%(p['page'],len(parts)))+'$'+episode_id(item['bvid'],p['page']) for p in parts)

def card(x,spoiler=True):
    title=x['title']
    if spoiler:
        teams=[t for t in TEAMS if t in title]
        kind=classify(title,x['duration'])
        label={'highlight':'官方集锦','replay':'长时比赛回放候选','game':'比赛集锦候选','fragment':'单场比赛片段','top':'精彩进球排行','other':'官方NBA视频'}[kind]
        players=[p for p in ('库里','詹姆斯','东契奇','约基奇','文班亚马','文班','威少','爱德华兹','杜兰特','哈登','字母哥','恩比德','塔图姆','亚历山大','普拉姆利') if p in title]
        if not teams and not players:
            # Keep the topic when there is no identifiable matchup; hide scores/results.
            players=[p for p in ('扣篮','隔扣','拉杆','三分','助攻','封盖','训练','采访') if p in title]
        title=(' / '.join(teams or players[:2]) if teams or players else 'NBA')+'｜'+label
    n=x['duration']
    p=len(parts_for(x))
    return {'vod_id':x['bvid'],'vod_name':title,'vod_pic':'','vod_remarks':x['date']+'｜%d:%02d'%(n//60,n%60)+('｜%d集'%p if p>1 else '')+'｜B站官方'}

def paged(items,pg,spoiler=True):
    try:p=max(1,int(pg or 1))
    except (TypeError,ValueError):p=1
    return {'list':[card(x,spoiler) for x in items[(p-1)*24:p*24]],'page':p,'pagecount':max(1,(len(items)+23)//24),'limit':24,'total':len(items)}

class Spider(BaseSpider):
    def __init__(self):
        super().__init__();self.index_url=DEFAULT_INDEX;self._items=[];self._ts=None;self.spoiler=True;self.replay_only=False
    def init(self,extend=''):
        try:
            cfg=json.loads(extend) if isinstance(extend,str) and extend else (extend or {})
            self.replay_only=cfg.get('mode')=='replay'
            self.index_url=str(cfg.get('index_url') or (REPLAY_INDEX if self.replay_only else DEFAULT_INDEX));self.spoiler=cfg.get('spoiler',True) is not False
        except (ValueError,TypeError,AttributeError):self.index_url=DEFAULT_INDEX
    def getName(self):return 'B站官方经典长时录像' if self.replay_only else 'B站NBA官方公开视频'
    def getDependence(self):return []
    def items(self):
        if self._ts is None or time.monotonic()-self._ts>=300:
            try:
                from urllib.request import urlopen
                with urlopen(Request(self.index_url,headers={'User-Agent':AGENT}),timeout=12) as r:
                    b=r.read(2*1024*1024+1)
                if len(b)>2*1024*1024:raise ValueError('index_too_large')
                data=json.loads(b)
                self._items=replay_index(data) if self.replay_only else public_index(data)
            except Exception:pass
            self._ts=time.monotonic()
        return sorted([x for x in self._items if verified(x)],key=lambda x:x['pubdate'],reverse=True)
    def homeContent(self,filter):
        classes=[('replay','经典长时录像（抽样验证）')] if self.replay_only else CLASSES
        result={'class':[{'type_id':k,'type_name':v} for k,v in classes]}
        if filter:result['filters']={k:filter_rows() for k,v in classes}
        return result
    def homeVideoContent(self):return paged(self.items(),1,self.spoiler)
    def categoryContent(self,tid,pg,filter,extend):return paged([x for x in self.items() if selected(x,tid) and filter_match(x,extend)],pg,self.spoiler)
    def searchContent(self,key,quick,pg='1'):
        terms=str(key).lower().split()
        return paged([x for x in self.items() if all(t in (x['title']+' '+x['date']+' NBA').lower() for t in terms)],pg,self.spoiler)
    def detailContent(self,ids):
        out=[]
        for x in self.items():
            if x['bvid'] not in ids:continue
            c=card(x,self.spoiler)
            c.update({'vod_play_from':'B站公开原始MP4','vod_play_url':episode_playlist(x),'vod_content':'仅普通公开投稿，原平台匿名许可的画质。播放时实时获取原始地址；回放完整性仍须核验。'})
            out.append(c)
        return {'list':out}
    def playerContent(self,flag,id,vipFlags):
        try:bvid,page=parse_episode(id)
        except ValueError:return {'parse':0,'jx':0,'url':'','msg':'无效视频选集'}
        item=next((x for x in self.items() if x['bvid']==bvid),None)
        if not item or page>len(parts_for(item)):return {'parse':0,'jx':0,'url':'','msg':'视频不在已验证目录内'}
        try:
            if self.replay_only:
                current=replay_record(bvid,view(bvid),item['owner_mid'])
                if not current or not certified_team(item['owner_mid'],item['owner_name']):raise ValueError('not_public_or_pages_changed')
            else:current=record(bvid,view(bvid),item['owner_mid'])
            if not current or part_signature(item)!=part_signature(current):raise ValueError('not_public_or_pages_changed')
            part=parts_for(current)[page-1]
            u=original_media(bvid,part)
            return {'parse':0,'jx':0,'url':u,'format':'video/mp4','header':headers(bvid)}
        except Exception as exc:
            if isinstance(exc,HTTPError):msg='上游HTTP '+str(exc.code)
            elif isinstance(exc,ApiError):msg='B站接口错误 '+str(exc.code)
            elif isinstance(exc,ValueError) and str(exc)=='not_public_or_pages_changed':msg='投稿权限或分P信息已变化，等待复查'
            else:msg='原始媒体不可用或当前网络受限'
            return {'parse':0,'jx':0,'url':'','msg':msg}
    def action(self,action):return {'msg':'本源仅使用内置播放器'}
    def isVideoFormat(self,url):return url_ok(url,True)
    def manualVideoCheck(self):return False
    def localProxy(self,param):return [404,'text/plain','Not supported']
    def destroy(self):self._items=[];self._ts=None
