import unittest
from datetime import datetime,timezone
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from bili import official as o,replay_audit as a
from bili import update as u

BV='BV1GT7h6DEFB'
MEDIA='https://upos-hz-mirrorakam.akamaized.net/example.mp4?token=fixture'
V={'bvid':BV,'owner':{'name':'多伦多猛龙','mid':123},'rights':{},'cid':456,'duration':5876,'title':'2019年东决G3猛龙vs雄鹿全场回放','pubdate':1782385200,'pages':[{'cid':456,'page':1,'duration':5876}]}
class Tests(unittest.TestCase):
    def test_admission(self):
        self.assertIsNotNone(o.replay_record(BV,V))
        self.assertIsNone(o.replay_record(BV,{**V,'rights':{'no_reprint':1}}))
        self.assertIsNone(o.replay_record(BV,{**V,'title':'2019猛龙雄鹿长集锦'}))
        self.assertIsNone(o.replay_record(BV,{**V,'duration':600}))
        self.assertIsNone(o.replay_record(BV,{**V,'owner':{'mid':123,'name':'其他账号'}}))
        self.assertIsNone(o.replay_record('BV1xyGc6LEkJ',V))
    def test_identity(self):
        with patch.object(o,'request',return_value={'card':{'mid':'123','name':'多伦多猛龙','official_verify':{'type':1,'desc':'NBA多伦多猛龙球队官方账号'}}}):
            self.assertTrue(o.certified_team(123,'多伦多猛龙'))
        with patch.object(o,'request',return_value={'card':{'mid':'123','name':'多伦多猛龙','official_verify':{'type':-1,'desc':''}}}):
            self.assertFalse(o.certified_team(123,'多伦多猛龙'))
    def test_long_media_samples(self):
        item=o.replay_record(BV,V)
        from unittest.mock import Mock
        decode=Mock(return_value=12)
        with patch.object(o,'original_media',return_value=MEDIA) as m,patch.object(o,'check_header',return_value=True):
            with self.assertRaises(ValueError):a.verify_long_parts(item,2,decode)
            self.assertEqual(m.call_count,0)
            parts=a.verify_long_parts(item,3,decode)
            self.assertEqual([x.kwargs['seek'] for x in decode.call_args_list],[0,2938,5866])
        x={**item,'parts':parts,'status':'decode_ok','identity_verified':True,'frames':36,'checked_at':datetime.now(timezone.utc).isoformat()}
        self.assertEqual(o.replay_index({'items':[x]}),[x])
        self.assertEqual(o.replay_index({'items':[{**x,'identity_verified':False}]}),[])
        self.assertEqual(o.replay_index({'items':[{**x,'parts':[{**parts[0],'seek_samples':1}]}]}),[])
    def test_no_empty_config(self):
        with TemporaryDirectory() as d:
            root=Path(d);a.publish_configs(root,u.atomic,[])
            self.assertFalse((root/'replay.json').exists())
    def test_denial_stop(self):
        from urllib.error import HTTPError
        with TemporaryDirectory() as d,patch.object(o,'view',side_effect=HTTPError('',403,'denied',None,None)) as call:
            root=Path(d);(root/'data').mkdir()
            used,stopped,r=a.run(root,datetime.now(timezone.utc),12,lambda *a,**k:12,u.error,u.denied,u.atomic,u.load)
            self.assertTrue(stopped);self.assertEqual(call.call_count,1)
            self.assertFalse((root/'replay.json').exists())
if __name__=='__main__':unittest.main()
