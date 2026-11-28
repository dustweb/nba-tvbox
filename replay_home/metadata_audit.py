"""One public metadata-only audit. No request to the returned media/CDN."""
import json,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from replay_home import cctv as c

def main():
    rows=c.candidates(json.loads((ROOT/'data/index.json').read_text(encoding='utf-8')))
    row=next((x for x in rows if x['date']=='2026-11-28' and '湖人VS马刺' in x['title']),None)
    report={'checked_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),'status':'candidate_missing','media_requested':False}
    if row:
        report.update(date=row['date'],title=row['title'])
        try:
            data,n=c.fetch_metadata(row)
            report.update(status='metadata_ok',duration=n,hls_fields=c.hls_diagnostics(data))
            try:c.choose_hls(data);report['selection']='approved'
            except c.HlsSelectionError as e:report['selection']=e.code
        except Exception as e:report['status']=c.status(e)
    (ROOT/'data/cctv-metadata-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
