"""Configure published GitHub entry points after repository creation."""
import json, re, sys
from pathlib import Path
repo, branch = sys.argv[1:3]
if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo): raise ValueError('Invalid repository name')
if not re.fullmatch(r'[A-Za-z0-9_./-]+', branch): raise ValueError('Invalid branch name')
root = Path(__file__).resolve().parents[1]
base = f'https://raw.githubusercontent.com/{repo}/{branch}/'
for name in ('tvbox.json', 'tvbox-legacy.json', 'sports.json'):
    p = root/name
    c = json.loads(p.read_text(encoding='utf-8'))
    if name in ('tvbox.json', 'sports.json'):
        c['sites'][0]['api'] = base + 'spider/nba.py'
        c['sites'][0]['ext'] = json.dumps({'index_url': base + 'data/index.json'})
    else:
        c['sites'][0]['ext'] = base + 'spider/nba.py'
    p.write_text(json.dumps(c, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
