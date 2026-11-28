#!/usr/bin/env python3
"""LAN-only TVBox type-1 JSON API. Redirects to public official media; no proxy."""
import hashlib, json, os, re, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from spider import nba,espn,official_clips

ROOT=Path(__file__).resolve().parent
INDEX=ROOT/'data/index.json'
HEALTH=ROOT/'data/health.json'
YOUTUBE=ROOT/'data/youtube.json'
ESPN=ROOT/'data/espn.json'
ESPN_HEALTH=ROOT/'data/espn-health.json'
NEWSROOM=ROOT/'data/newsroom.json'
CLASSES={str(i+1): (key,name) for i,(key,name) in enumerate(nba.CLASSES)}

def item_id(item):
    return hashlib.sha256(item['url'].encode()).hexdigest()[:24]

def items():
    try:
        data=json.loads(INDEX.read_text(encoding='utf-8'))
        return [x for x in data.get('items',[]) if isinstance(x,dict) and nba.official_page(x.get('url','')) and isinstance(x.get('title'),str)]
    except (OSError,ValueError):
        return []

def valid_base(host):
    override=os.getenv('NBA_BASE_URL','').rstrip('/')
    if override:
        u=urlsplit(override)
        if u.scheme not in ('http','https') or not u.hostname or u.path or u.query or u.fragment or u.username or u.password:
            raise ValueError('Invalid NBA_BASE_URL')
        return override
    if not re.fullmatch(r'[A-Za-z0-9.-]+(?::[0-9]{1,5})?',host):
        raise ValueError('Invalid Host')
    return 'http://'+host

def vod_card(item,base,detail=False):
    card=nba.card(item)
    card['vod_id']=item_id(item)
    card['type_id']=next((int(i) for i,(key,_) in CLASSES.items() if key==item.get('kind')),1)
    if detail:
        card.update({'vod_play_from':'央视公开HLS','vod_play_url':'播放$'+base+'/play/'+item_id(item)+'.m3u8',
                     'vod_content':'央视官方公开视频。清单及播放权限以官方实际返回为准。'})
    return card

def catalogue(query,base,records):
    def q(key,default=''): return query.get(key,[default])[0]
    ids=set(q('ids').split(',')) if q('ids') else set()
    if ids:
        return {'list':[vod_card(x,base,True) for x in records if item_id(x) in ids]}
    kind=CLASSES.get(q('t'),('all',''))[0]
    filtered=[x for x in records if (kind=='all' or kind==x.get('kind')) and nba.matches(x,q('team'),q('days'),q('wd'))]
    try: pg=max(1,min(10000,int(q('pg','1'))))
    except ValueError: pg=1
    count=len(filtered)
    result={'code':1,'msg':'ok','list':[vod_card(x,base) for x in filtered[(pg-1)*nba.PAGE:pg*nba.PAGE]],'page':pg,'pagecount':max(1,(count+nba.PAGE-1)//nba.PAGE),'limit':nba.PAGE,'total':count}
    if not q('ac') or q('ac')=='list':
        result['class']=[{'type_id':int(i),'type_name':name} for i,(_,name) in CLASSES.items()]
    return result

def espn_items():
    try:
        return [x for x in json.loads(ESPN.read_text(encoding='utf-8')).get('items',[]) if espn.verified(x)]
    except (OSError,ValueError):return []


def independent_catalogue(query,provider):
    def q(key,default=''):return query.get(key,[default])[0]
    if provider=='espn':
        records=espn_items();classes=espn.CLASSES
        make=espn.card
    else:
        try:records=official_clips.sorted_records([x for x in json.loads(NEWSROOM.read_text(encoding='utf-8')).get('items',[]) if official_clips.verified(x)])
        except (OSError,ValueError):records=[]
        classes=official_clips.CLASSES
        make=official_clips.card
    ids=set(q('ids').split(',')) if q('ids') else set()
    if ids:
        out=[]
        for item in records:
            if item['id'] not in ids:continue
            c=make(item);c.update({'vod_play_from':'原始MP4','vod_play_url':'播放$'+item['url'],'vod_content':'公开MP4短视频，非完整比赛。'});out.append(c)
        return {'list':out}
    kind=next((k for i,(k,n) in enumerate(classes,1) if str(i)==q('t')),'all')
    if provider=='espn':rows=[x for x in records if espn.match(x,q('wd'),kind)]
    else:rows=[x for x in records if q('wd').lower() in ('NBA '+x['title']+' '+x['date']).lower() and (kind=='all' or (kind=='recent' and official_clips.recent(x)) or (kind=='history' and not official_clips.recent(x)))]
    try:pg=max(1,int(q('pg','1')))
    except ValueError:pg=1
    return {'code':1,'msg':'ok','class':[{'type_id':i,'type_name':n} for i,(k,n) in enumerate(classes,1)],'list':[make(x) for x in rows[(pg-1)*24:pg*24]],'page':pg,'pagecount':max(1,(len(rows)+23)//24),'limit':24,'total':len(rows)}


class Handler(BaseHTTPRequestHandler):
    def send_json(self,obj,status=200):
        body=json.dumps(obj,ensure_ascii=False).encode('utf-8')
        self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def send_html(self,body):
        self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        p=urlsplit(self.path)
        try: base=valid_base(self.headers.get('Host',''))
        except ValueError: return self.send_json({'error':'invalid_base'},400)
        if p.path=='/':
            return self.send_html((ROOT/'web/index.html').read_bytes())
        if p.path in ('/data/index.json','/data/youtube.json'):
            target=INDEX if p.path.endswith('/index.json') else YOUTUBE
            try: return self.send_json(json.loads(target.read_text(encoding='utf-8')))
            except (OSError,ValueError): return self.send_json({'items':[],'status':'unavailable'},503)
        if p.path=='/tvbox.json':
            return self.send_json({'sites':[{'key':'nba_lan','name':'NBA央视｜局域网','type':1,'api':base+'/api.php/provide/vod/','searchable':1,'quickSearch':1,'filterable':0,'style':{'type':'rect','ratio':1.78}},{'key':'nba_espn_lan','name':'ESPN近期集锦｜局域网','type':1,'api':base+'/espn/api.php/provide/vod/','searchable':1,'quickSearch':1},{'key':'nba_clips_lan','name':'NBA官网公开短片｜局域网','type':1,'api':base+'/clips/api.php/provide/vod/','searchable':1,'quickSearch':1}]})
        if p.path in ('/api.php/provide/vod','/api.php/provide/vod/'):
            return self.send_json(catalogue(parse_qs(p.query),base,items()))
        if p.path.rstrip('/') in ('/espn/api.php/provide/vod','/clips/api.php/provide/vod'):
            return self.send_json(independent_catalogue(parse_qs(p.query),p.path.split('/')[1]))
        if p.path=='/health':
            try: health=json.loads(HEALTH.read_text(encoding='utf-8'))
            except (OSError,ValueError): health={'catalogue':'unknown'}
            return self.send_json({'service':'ok','index_items':len(items()),'upstream':health,'espn_verified':len(espn_items()),'youtube':{'status':'disabled'},'yangshipin':{'status':'official_web_only','direct_play':'unverified'}})
        m=re.fullmatch(r'/play/([a-f0-9]{24})\.m3u8',p.path)
        if m:
            record=next((x for x in items() if item_id(x)==m.group(1)),None)
            if not record: return self.send_json({'error':'unknown_id'},404)
            try:
                url=nba.hls(nba.info(record['url']))
                # Only redirect to the official API's unmodified URL; never act as an open proxy.
                if any(c in url for c in '\r\n'): raise ValueError('invalid media URL')
                self.send_response(302); self.send_header('Location',url); self.send_header('Cache-Control','no-store'); self.end_headers()
            except Exception as exc:
                self.send_json({'error':nba.failure_code(exc)},502)
            return
        return self.send_json({'error':'not_found'},404)

if __name__=='__main__':
    port=int(os.getenv('PORT','8765'))
    ThreadingHTTPServer((os.getenv('BIND','0.0.0.0'),port),Handler).serve_forever()
