# -*- coding: utf-8 -*-
"""NBA newsroom public MP4 clips with verified dynamic index. No web fallback."""
import json
import re
import time
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider: pass

CLIPS = [
    {'id':'klay','title':'汤普森比赛三分片段','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Klay.mp4','source':'https://www.nba.com/news/the-athletic-klay-thompson-love-for-the-game-keeps-him-going'},
    {'id':'hawks_challenge','title':'湖人对老鹰比赛片段（一）','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Hawks-failed-challenge.mp4','source':'https://www.nba.com/news/the-athletic-lakers-reveal-their-blueprint'},
    {'id':'luka','title':'东契奇比赛片段','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Luka-7th-turnover.mp4','source':'https://www.nba.com/news/the-athletic-lakers-reveal-their-blueprint'},
    {'id':'stew_queta','title':'斯图尔特对凯尔特人防守片段','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Stew-block-on-Queta.mp4','source':'https://www.nba.com/news/the-athletic-secret-to-isaiah-stewarts-shot-blocking-prowess'},
    {'id':'stew_hawks','title':'斯图尔特对老鹰防守片段','date':'2026-01','url':'https://cdn.nba.com/manage/2026/01/Stew-block-on-Hawks.mp4','source':'https://www.nba.com/news/the-athletic-secret-to-isaiah-stewarts-shot-blocking-prowess'},
]

DEFAULT_INDEX = 'https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/newsroom.json'
CLASSES=[('recent','近期官网文章片段'),('history','历史短片'),('all','全部公开短片')]
PAGE=24

def valid_media(url):
    if not isinstance(url,str) or len(url)>1000 or any(c in url for c in '\r\n'):return False
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname=='cdn.nba.com' and p.port in (None,443) and not p.username and not p.password and not p.query and not p.fragment and bool(re.fullmatch(r'/manage/\d{4}/\d{2}/[^/]+\.mp4',p.path,re.I))
    except ValueError:return False

def valid_source(url):
    if not isinstance(url,str):return False
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname=='www.nba.com' and p.port in (None,443) and not p.username and not p.password and not p.query and not p.fragment and bool(re.fullmatch(r'/(?:[a-z0-9-]+/)?news/[a-z0-9-]+/?',p.path,re.I))
    except ValueError:return False

def verified(x):
    if not isinstance(x,dict) or x.get('status')!='decode_ok' or not valid_media(x.get('url')) or not valid_source(x.get('source')):return False
    if not isinstance(x.get('id'),str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',x['id']):return False
    if not isinstance(x.get('title'),str) or not 0<len(x['title'])<=200:return False
    if not isinstance(x.get('date'),str) or not re.fullmatch(r'\d{4}-\d{2}(?:-\d{2})?',x['date']):return False
    if not isinstance(x.get('frames'),int) or x['frames']<1:return False
    try:
        stamp=datetime.fromisoformat(x['checked_at'].replace('Z','+00:00'))
        age=datetime.now(timezone.utc)-stamp
        return timedelta(0)<=age<=timedelta(days=14)
    except (KeyError,TypeError,ValueError,AttributeError):return False

def recent(x):
    # The date is the article publication date, not the game date.
    if x.get('kind')!='newsroom' or len(x.get('date',''))!=10:return False
    try:
        age=datetime.now(timezone.utc).date()-datetime.fromisoformat(x['date']).date()
        return timedelta(0)<=age<=timedelta(days=30)
    except ValueError:return False

def sorted_records(records):
    return sorted(records,key=lambda x:(recent(x),x['date'],x['id']),reverse=True)

def card(x):
    n='近期官网文章片段' if recent(x) else '历史短片'
    return {'vod_id':x['id'],'vod_name':x['title'],'vod_pic':'','vod_remarks':x['date']+'｜'+n+'・非全场'}

def page(items,pg):
    try:p=max(1,int(pg or 1))
    except (ValueError,TypeError):p=1
    return {'list':[card(x) for x in items[(p-1)*PAGE:p*PAGE]],'page':p,'pagecount':max(1,(len(items)+PAGE-1)//PAGE),'limit':PAGE,'total':len(items)}

def detail(x):
    c=card(x)
    c.update({'vod_play_from':'NBA官网原始MP4','vod_play_url':'播放$'+x['id'],'vod_content':'NBA官网文章公开短片，不是完整录像。日期为文章发布日期或媒体月份；来源：'+x['source']})
    return c

class Spider(BaseSpider):
    def __init__(self):
        super().__init__();self.index_url='';self._items=list(CLIPS);self._ts=None
    def init(self,extend=''):
        try:
            cfg=json.loads(extend) if isinstance(extend,str) and extend else (extend or {})
            self.index_url=str(cfg.get('index_url',''))
        except (ValueError,AttributeError,TypeError):self.index_url=''
    def getName(self):return 'NBA官网公开短片'
    def getDependence(self):return []
    def items(self):
        if not self.index_url:return sorted_records(self._items)
        if self._ts is None or time.monotonic()-self._ts>=300:
            try:
                with urlopen(Request(self.index_url,headers={'User-Agent':'NBA-TVBox/1.0 public catalogue'}),timeout=12) as r:
                    data=r.read(2*1024*1024+1)
                if len(data)>2*1024*1024:raise ValueError('Index too large')
                self._items=[x for x in json.loads(data).get('items',[]) if verified(x)]
            except Exception:
                # Keep in-memory verified entries only; bundled historical entries are legacy only.
                self._items=[x for x in self._items if verified(x)]
            self._ts=time.monotonic()
        return sorted_records([x for x in self._items if verified(x)])
    def homeContent(self,filter):return {'class':[{'type_id':k,'type_name':v} for k,v in CLASSES]}
    def homeVideoContent(self):return page(self.items(),1)
    def categoryContent(self,tid,pg,filter,extend):
        records=self.items()
        if tid=='recent':records=[x for x in records if recent(x)]
        elif tid in ('history','clips'):records=[x for x in records if not recent(x)]
        return page(records,pg)
    def searchContent(self,key,quick,pg='1'):
        terms=str(key).lower().split()
        return page([x for x in self.items() if all(t in ('NBA '+x['title']+' '+x['date']).lower() for t in terms)],pg)
    def detailContent(self,ids):return {'list':[detail(x) for x in self.items() if x['id'] in ids]}
    def playerContent(self,flag,id,vipFlags):
        item=next((x for x in self.items() if x['id']==id),None)
        if not item:return {'parse':0,'jx':0,'url':'','msg':'视频不在有效公开目录内'}
        return {'parse':0,'jx':0,'url':item['url'],'format':'video/mp4'}
    def action(self,action):return {'msg':'本源只支持内置播放器'}
    def isVideoFormat(self,url):return valid_media(url)
    def manualVideoCheck(self):return False
    def localProxy(self,param):return [404,'text/plain','Not supported']
    def destroy(self):self._items=[];self._ts=None
