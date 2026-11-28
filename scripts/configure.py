"""Rewrite the repository URLs after a fork, preserving source modes."""
import json,re,sys
from pathlib import Path
repo,branch=sys.argv[1:3]
if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo): raise ValueError('Invalid repository')
if not re.fullmatch(r'[A-Za-z0-9_./-]+',branch): raise ValueError('Invalid branch')
root=Path(__file__).resolve().parents[1]
base=f'https://raw.githubusercontent.com/{repo}/{branch}/'
for name in ('tvbox.json','sports.json','tvbox-legacy.json'):
    p=root/name
    c=json.loads(p.read_text(encoding='utf-8'))
    for site in c['sites']:
        if name=='tvbox-legacy.json':
            site['ext']=base+'spider/nba.py'
        else:
            site['api']=base+'spider/nba.py'
            opts=json.loads(site.get('ext','{}'))
            opts['index_url']=base+'data/index.json'
            opts['youtube_index']=base+'data/youtube.json'
            site['ext']=json.dumps(opts,ensure_ascii=False)
    p.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
