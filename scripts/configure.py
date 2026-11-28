"""Generate direct and full GitHub-proxy TVBox configurations."""
import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROXY_CONFIGS = {
    'sports-proxy.json': ('sports.json', 'https://gh-proxy.com/'),
    'sports-ghfast.json': ('sports.json', 'https://ghfast.top/'),
    'tvbox-proxy.json': ('tvbox.json', 'https://gh-proxy.com/'),
    'tvbox-ghfast.json': ('tvbox.json', 'https://ghfast.top/'),
    'native-proxy.json': ('sports.json', 'https://gh-proxy.com/'),
    'native-ghfast.json': ('sports.json', 'https://ghfast.top/'),
}


def raw_base(repo, branch):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise ValueError('Invalid repository')
    if not re.fullmatch(r'[A-Za-z0-9_./-]+', branch):
        raise ValueError('Invalid branch')
    return f'https://raw.githubusercontent.com/{repo}/{branch}/'


def rewrite(config, base, prefix='', legacy=False):
    result = copy.deepcopy(config)
    for site in result['sites']:
        if legacy:
            site['ext'] = base + 'spider/nba.py'
            continue
        if site['key']=='nba_espn':
            site['api']=prefix+base+'spider/espn.py'
            site['ext']=json.dumps({'index_url':prefix+base+'data/espn.json','mode':'direct'},ensure_ascii=False)
            continue
        if site['key']=='nba_official_clips':
            site['api']=prefix+base+'spider/official_clips.py'
            site['ext']=json.dumps({'index_url':prefix+base+'data/newsroom.json','mode':'direct'},ensure_ascii=False)
            continue
        site['api'] = prefix + base + 'spider/nba.py'
        opts = json.loads(site.get('ext', '{}'))
        opts['index_url'] = prefix + base + 'data/index.json'
        opts.pop('youtube_index', None)
        site['ext'] = json.dumps(opts, ensure_ascii=False)
    return result


def generate(repo, branch, root=ROOT):
    base = raw_base(repo, branch)
    direct = {}
    for name in ('sports.json', 'tvbox.json', 'tvbox-legacy.json'):
        config = json.loads((root / name).read_text(encoding='utf-8'))
        direct[name] = rewrite(config, base, legacy=name=='tvbox-legacy.json')
    outputs = dict(direct)
    outputs['native.json'] = copy.deepcopy(direct['sports.json'])
    for name, (source, prefix) in PROXY_CONFIGS.items():
        outputs[name] = rewrite(direct[source], base, prefix)
    # Separate no-Python diagnostics. Native playback still depends on client M3U support.
    for name,prefix in (('mp4-test.json',''),('mp4-test-proxy.json','https://gh-proxy.com/'),('mp4-test-ghfast.json','https://ghfast.top/')):
        outputs[name]={'sites':[],'lives':[{'name':'NBA已解码历史短片（点播测试）','type':0,'url':prefix+base+'data/verified-clips.m3u','playerType':1}]}
    for name, config in outputs.items():
        (root / name).write_text(json.dumps(config, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return outputs


if __name__ == '__main__':
    generate(*sys.argv[1:3])
