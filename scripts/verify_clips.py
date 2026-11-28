"""Verify public NBA newsroom media by decoding real frames. Build a static test M3U.
No media downloads saved, no bypass, no user credentials; stop on access denial.
"""
import json,re,shutil,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request,build_opener
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from spider import official_clips,espn,nba
from scripts.update import write_json
from scripts import newsroom

def allowed(url):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname=='cdn.nba.com' and p.port in (None,443) and not p.username and not p.password and not p.query and not p.fragment and bool(re.fullmatch(r'/manage/\d{4}/\d{2}/[^/]+\.mp4',p.path,re.I))
    except (ValueError,TypeError):return False

def check_header(url):
    if not allowed(url):raise ValueError('Unexpected newsroom MP4 URL')
    req=Request(url,headers={'User-Agent':'NBA-TVBox/1.0 public video test','Range':'bytes=0-4095'})
    with build_opener(espn.SafeRedirect(allowed)).open(req,timeout=12) as response:
        if response.status not in (200,206):return False
        if response.headers.get_content_type() not in ('video/mp4','application/octet-stream','video/quicktime'):return False
        b=response.read(4096)
        return len(b)>=12 and b[4:8]==b'ftyp'

def decode(url):
    if not allowed(url):raise ValueError('Unexpected newsroom MP4 URL')
    if not shutil.which('ffmpeg'):return {'status':'ffmpeg_missing','frames':0}
    try:
        r=subprocess.run(['ffmpeg','-nostdin','-v','error','-rw_timeout','8000000','-protocol_whitelist','https,tls,tcp,crypto','-i',url,'-map','0:v:0','-frames:v','12','-progress','pipe:1','-f','null','-'],capture_output=True,text=True,timeout=25)
        frames=max([int(x) for x in re.findall(r'^frame=\s*(\d+)',r.stdout,re.M)]+[0])
        return {'status':'decode_ok' if r.returncode==0 and frames>0 else 'decode_failed','frames':frames}
    except subprocess.TimeoutExpired:return {'status':'decode_timeout','frames':0}

def playlist(items):
    lines=['#EXTM3U']
    for item in items:
        if item.get('status')!='decode_ok' or not allowed(item.get('url','')):continue
        title=str(item['title']).replace('\r',' ').replace('\n',' ').replace(',','，')
        group='NBA官网近期文章片段（非全场）' if official_clips.recent(item) else 'NBA官网历史短片（非全场）'
        lines.extend(['#EXTINF:-1 group-title="'+group+'",'+title,item['url']])
    return '\n'.join(lines)+'\n'

def main():
    if not shutil.which('ffmpeg'):
        raise RuntimeError('FFmpeg required; preserve existing verified catalogue')
    rows=[];verified=[]
    recent_candidates,discovery=newsroom.discover()
    # Revalidate prior verified newsroom clips, even if an article is temporarily absent.
    path=ROOT/'data/newsroom.json'
    try:old=json.loads(path.read_text(encoding='utf-8')).get('items',[])
    except (OSError,ValueError):old=[]
    candidate_map={x['url']:x for x in official_clips.CLIPS}
    for x in old:
        if official_clips.verified(x) and x.get('kind')=='newsroom':candidate_map[x['url']]=x
    for x in recent_candidates[:25]:candidate_map[x['url']]=x
    candidates=list(official_clips.CLIPS)+[x for x in candidate_map.values() if x['url'] not in {c['url'] for c in official_clips.CLIPS}]
    stamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
    for item in candidates[:30]:
        row={'id':item['id'],'title':item['title'],'status':'unknown','frames':0}
        try:
            if check_header(item['url']):
                row.update(decode(item['url']))
                if row['status']=='decode_ok':verified.append({**item,**row,'checked_at':stamp,'kind':item.get('kind','history')})
            else:row['status']='invalid_mp4_header'
        except Exception as exc:
            row['status']=nba.failure_code(exc)
        rows.append(row)
        if row['status'] in ('http_401','http_403','http_429'):break
    verified=official_clips.sorted_records(verified)
    report={'checked_at':stamp,'decoded_count':len(verified),'recent_count':sum(official_clips.recent(x) for x in verified),'discovery':discovery,'items':rows,'note':'Only decoded frames of public MP4, not complete video or TV acceptance. Article date is not game date.'}
    write_json(ROOT/'data/decode-health.json',report)
    write_json(path,{'source':'NBA public newsroom MP4','updated_at':stamp,'items':verified})
    path=ROOT/'data/verified-clips.m3u'
    tmp=path.with_suffix('.tmp');tmp.write_text(playlist(verified),encoding='utf-8');tmp.replace(path)
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
