"""Stable release configs: tagged code and rolling public metadata."""
import argparse,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PREFIXES={'':'','-proxy':'https://gh-proxy.com/','-ghfast':'https://ghfast.top/'}

def make_configs(repo,branch,version):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):raise ValueError('invalid repository')
    if not re.fullmatch(r'[A-Za-z0-9_./-]+',branch):raise ValueError('invalid branch')
    if not re.fullmatch(r'1\.\d+\.\d+',version):raise ValueError('not a stable 1.x version')
    data_root=f'https://raw.githubusercontent.com/{repo}/{branch}/'
    code_root=f'https://raw.githubusercontent.com/{repo}/v{version}/'
    out={}
    for suffix,prefix in PREFIXES.items():
        def site(key,name,script,index,opts,filters,timeout):
            ext={**opts,'index_url':prefix+data_root+index}
            return {'key':key,'name':name,'type':3,'api':prefix+code_root+script,
                    'ext':json.dumps(ext,ensure_ascii=False,separators=(',',':')),
                    'searchable':1,'quickSearch':1,'filterable':filters,
                    'style':{'type':'rect','ratio':1.78},'timeout':timeout}
        bili=site('nba_bili_official','NBA｜B站官方公开视频','bili/official.py','data/bili-nba.json',{'spoiler':True},1,40)
        official=site('nba_official_clips','NBA｜已解码官网短片','spider/official_clips.py','data/newsroom.json',{'mode':'direct'},0,30)
        out['v1'+suffix+'.json']={'sites':[bili,official]}
        out['v1-bili'+suffix+'.json']={'sites':[bili]}
    return out

def main():
    p=argparse.ArgumentParser()
    p.add_argument('repo');p.add_argument('branch');p.add_argument('version');p.add_argument('--check',action='store_true')
    args=p.parse_args()
    for path,obj in make_configs(args.repo,args.branch,args.version).items():
        target=ROOT/path
        if args.check:
            if json.loads(target.read_text(encoding='utf-8'))!=obj:raise SystemExit('Config mismatch: '+path)
        else:target.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Stable configuration validation passed' if args.check else 'Stable configurations generated')
if __name__=='__main__':main()
