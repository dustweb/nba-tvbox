import unittest
import json
import threading
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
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
    def test_http_endpoints(self):
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs): return None
        http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        thread=threading.Thread(target=http.serve_forever,daemon=True); thread.start()
        base='http://127.0.0.1:'+str(http.server_address[1]); opener=build_opener(NoRedirect())
        try:
            with patch.object(server,'items',return_value=[ITEM]), patch.object(nba,'info',return_value={'status':'001','hls_url':'https://example.org/master.m3u8'}):
                config=json.loads(opener.open(base+'/tvbox.json',timeout=3).read())
                self.assertEqual(config['sites'][0]['type'],1)
                self.assertEqual(config['sites'][0]['api'],base+'/api.php/provide/vod/')
                self.assertIn(b'NBA',opener.open(base+'/',timeout=3).read())
                self.assertEqual(json.loads(opener.open(base+'/health',timeout=3).read())['index_items'],1)
                with self.assertRaises(HTTPError) as caught: opener.open(base+'/play/'+server.item_id(ITEM)+'.m3u8',timeout=3)
                self.assertEqual(caught.exception.code,302)
                self.assertEqual(caught.exception.headers['Location'],'https://example.org/master.m3u8')
        finally:
            http.shutdown(); http.server_close(); thread.join(timeout=3)
if __name__=='__main__': unittest.main()
