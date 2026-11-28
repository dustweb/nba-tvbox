import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.configure import generate, PROXY_CONFIGS, raw_base
from spider import nba

ROOT = Path(__file__).resolve().parents[1]
BASE = raw_base('dustweb/nba-tvbox', 'main')


class TestProxyConfig(unittest.TestCase):
    def test_all_published_configs(self):
        for name, (source, prefix) in PROXY_CONFIGS.items():
            with self.subTest(name=name):
                data = json.loads((ROOT / name).read_text(encoding='utf-8'))
                direct = json.loads((ROOT / source).read_text(encoding='utf-8'))
                self.assertEqual(len(data['sites']), len(direct['sites']))
                for site, original in zip(data['sites'], direct['sites']):
                    self.assertEqual(site['key'], original['key'])
                    if site['key']=='nba_espn':
                        self.assertEqual(site['api'],prefix+BASE+'spider/espn.py')
                        self.assertEqual(json.loads(site['ext'])['index_url'],prefix+BASE+'data/espn.json')
                        continue
                    if site['key']=='nba_official_clips':
                        self.assertEqual(site['api'],prefix+BASE+'spider/official_clips.py')
                        self.assertEqual(json.loads(site['ext'])['index_url'],prefix+BASE+'data/newsroom.json')
                        continue
                    self.assertEqual(site['api'], prefix+BASE+'spider/nba.py')
                    opts = json.loads(site['ext'])
                    self.assertEqual(opts['index_url'], prefix+BASE+'data/index.json')
                    self.assertEqual(opts['mode'], 'direct')
                    self.assertEqual(opts['mode'], json.loads(original['ext'])['mode'])
                    spider = nba.Spider()
                    spider.init(site['ext'])
                    self.assertEqual(spider.index_url, opts['index_url'])
                    self.assertNotIn('web',spider.action('portal:cctv'))
                    with patch.object(nba,'fetch',return_value=json.dumps({'items':[
                        {'url':'https://sports.cctv.com/2026/11/25/VIDE9l5hdiKSWxiRBMUgzQsa261125.shtml',
                         'title':'[NBA]比赛','kind':'candidate','date':'2026-11-25'}
                    ]})) as fetch:
                        self.assertEqual(len(spider.items()),1)
                        fetch.assert_called_once_with(opts['index_url'])

    def test_default_sources_are_native(self):
        for name in ('sports.json','sports-local.json','tvbox.json','tvbox-local.json','native.json'):
            config=json.loads((ROOT/name).read_text(encoding='utf-8'))
            self.assertTrue(config['sites'])
            self.assertTrue(all(s['key']=='nba_official_clips' or json.loads(s['ext'])['mode']=='direct' for s in config['sites']))

    def test_generation_is_repeatable(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in ('sports.json','tvbox.json','tvbox-legacy.json'):
                (root/name).write_bytes((ROOT/name).read_bytes())
            first = generate('owner/fork', 'main', root)
            second = generate('owner/fork', 'main', root)
            self.assertEqual(first,second)
            for name, (_, prefix) in PROXY_CONFIGS.items():
                for site in second[name]['sites']:
                    if site['key']=='nba_espn':
                        self.assertEqual(site['api'],prefix+'https://raw.githubusercontent.com/owner/fork/main/spider/espn.py')
                        self.assertEqual(json.loads(site['ext'])['index_url'],prefix+'https://raw.githubusercontent.com/owner/fork/main/data/espn.json')
                        continue
                    if site['key']=='nba_official_clips':
                        self.assertEqual(site['api'],prefix+'https://raw.githubusercontent.com/owner/fork/main/spider/official_clips.py')
                        self.assertEqual(json.loads(site['ext'])['index_url'],prefix+'https://raw.githubusercontent.com/owner/fork/main/data/newsroom.json')
                        continue
                    self.assertEqual(site['api'],prefix+'https://raw.githubusercontent.com/owner/fork/main/spider/nba.py')
                    self.assertEqual(json.loads(site['ext'])['index_url'],prefix+'https://raw.githubusercontent.com/owner/fork/main/data/index.json')
            self.assertEqual(second['sports.json']['sites'][0]['api'],'https://raw.githubusercontent.com/owner/fork/main/spider/nba.py')

if __name__ == '__main__':
    unittest.main()
