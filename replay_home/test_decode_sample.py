import unittest
from unittest.mock import Mock,patch
from urllib.error import HTTPError
from replay_home import cctv,decode_sample as d

HLS='https://hls.cntv.kcdnvip.com/asp/original.m3u8'
def playlist():
    return '#EXTM3U\n'+''.join('#EXTINF:10,\nseg%d.ts\n'%i for i in range(420))+'#EXT-X-ENDLIST\n'
class Tests(unittest.TestCase):
    def test_only_in_memory_segment_urls(self):
        p=cctv.manifest(HLS,4200,lambda u:playlist())
        self.assertNotIn('_segment_urls',p)
        p=cctv.manifest(HLS,4200,lambda u:playlist(),include_segments=True)
        self.assertEqual(len(p['_segment_urls']),420)
        reader=Mock(return_value=b'fixture');decoder=Mock(return_value=12)
        rows=d.check_segments(p,reader,decoder)
        self.assertEqual([r['position'] for r in rows],['begin','middle','end'])
        self.assertEqual([r['segment_index'] for r in rows],[0,210,419])
        self.assertEqual(reader.call_count,3)
        self.assertNotIn('https://',str(rows))
    def test_refusal_stops_immediately(self):
        p=cctv.manifest(HLS,4200,lambda u:playlist(),include_segments=True)
        reader=Mock(side_effect=HTTPError(HLS,403,'refused',None,None))
        with self.assertRaises(HTTPError):d.check_segments(p,reader,Mock())
        self.assertEqual(reader.call_count,1)
    def test_unknown_layout_is_not_decoded(self):
        p=cctv.manifest(HLS,4200,lambda u:playlist().replace('#EXTM3U','#EXTM3U\n#EXT-X-MAP:URI="init.mp4"'),include_segments=True)
        reader=Mock()
        with self.assertRaises(ValueError):d.check_segments(p,reader,Mock())
        self.assertEqual(reader.call_count,0)
    def test_ffmpeg_has_no_network_protocols(self):
        from types import SimpleNamespace
        with patch.object(d.shutil,'which',return_value='/usr/bin/ffmpeg'),patch.object(d.subprocess,'run',return_value=SimpleNamespace(stdout=b'frame=12\n',returncode=0)) as run:
            self.assertEqual(d.decode_buffer(b'test'),12)
            self.assertEqual(run.call_args.args[0][run.call_args.args[0].index('-protocol_whitelist')+1],'pipe')
            self.assertEqual(run.call_args.kwargs['input'],b'test')
    def test_missing_ffmpeg(self):
        with patch.object(d.shutil,'which',return_value=None):
            with self.assertRaises(ValueError):d.decode_buffer(b'fixture')
if __name__=='__main__':unittest.main()
