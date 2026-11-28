"""Local, explicit opt-in sampling of three approved clear HLS MPEG-TS segments.
Never run this in cloud workflows. No media URL, credential or video bytes saved.
FFmpeg sees a bounded stdin buffer and cannot open network resources.
"""
import re,shutil,subprocess
from urllib.request import Request,build_opener
from replay_home import cctv

MAX_BYTES=4*1024*1024

def positions(count):
    if type(count) is not int or count<3:raise ValueError('not_enough_segments')
    return (('begin',0),('middle',count//2),('end',count-1))

def read_sample(url):
    if not cctv.media_origin(url):raise ValueError('origin_not_approved')
    request=Request(url,headers={**cctv.HEADERS,'Range':'bytes=0-'+str(MAX_BYTES-1),'Accept-Encoding':'identity'})
    with build_opener(cctv.SafeRedirect(cctv.media_origin)).open(request,timeout=12) as response:
        if response.status not in (200,206):raise ValueError('unexpected_media_response')
        body=response.read(MAX_BYTES)
    # Require MPEG-TS synchronization; decline encrypted, HTML or unknown media.
    if len(body)<3*188 or not all(body[i]==0x47 for i in (0,188,376)):
        raise ValueError('not_clear_mpeg_ts')
    return body

def decode_buffer(body):
    if not shutil.which('ffmpeg'):raise ValueError('ffmpeg_missing')
    try:
        p=subprocess.run(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','pipe','-f','mpegts','-i','pipe:0','-map','0:v:0','-frames:v','12','-progress','pipe:1','-f','null','-'],input=body,capture_output=True,timeout=15)
    except subprocess.TimeoutExpired:raise ValueError('decode_timeout')
    stdout=p.stdout.decode('utf-8','replace')
    frames=max([int(v) for v in re.findall(r'^frame=\s*(\d+)',stdout,re.M)]+[0])
    if p.returncode or frames<=0:raise ValueError('decode_failed')
    return frames

def check_segments(result,reader=None,decoder=None):
    if not result.get('_simple_ts'):raise ValueError('segment_layout_not_supported')
    urls=result.get('_segment_urls')
    if not isinstance(urls,list) or len(urls)!=result.get('segments'):raise ValueError('segment_count_mismatch')
    reader=reader or read_sample;decoder=decoder or decode_buffer
    rows=[]
    for where,i in positions(len(urls)):
        n=decoder(reader(urls[i]))
        if not isinstance(n,int) or n<=0:raise ValueError('decode_failed')
        rows.append({'position':where,'segment_index':i,'frames':n})
    return rows
