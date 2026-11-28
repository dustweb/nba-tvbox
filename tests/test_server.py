import unittest
from unittest.mock import patch
import server
from spider import nba
ITEM={'url':'https://sports.cctv.com/2026/11/25/VIDE9l5hdiKSWxiRBMUgzQsa261125.shtml','title':'[NBA]NBA杯11月25日：独行侠VS掘金','date':'2026-11-25','kind':'candidate','duration':0}
BASE='http://192.168.1.2:8765'
class TestServer(unittest.TestCase):
    def test_catalogue_search(self):
        self.assertEqual(server.catalogue({'wd':['独行侠']},BASE,[ITEM])['total'],1)
        self.assertEqual(server.catalogue({'wd':['湖人']},BASE,[ITEM])['total'],0)
    def test_detail(self):
        i=server.item_id(ITEM)
        card=server.catalogue({'ac':['detail'],'ids':[i]},BASE,[ITEM])['list'][0]
        self.assertEqual(card['vod_play_url'],'播放$'+BASE+'/play/'+i+'.m3u8')
        self.assertEqual(server.catalogue({'ids':['not-a-known-id']},BASE,[ITEM])['list'],[])
    def test_host(self):
        with patch.dict('os.environ',{'NBA_BASE_URL':''}):
            self.assertEqual(server.valid_base('192.168.1.2:8765'),BASE)
            with self.assertRaises(ValueError): server.valid_base('bad/host')
if __name__=='__main__': unittest.main()
