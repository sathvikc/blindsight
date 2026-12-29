"""Verify independently reviewed W-9 and crop pixel-grid spacing boundaries."""
import hashlib,json,math,runpy,sys
from pathlib import Path
from blindsight import locate_text,__version__
D=Path(__file__).resolve().parent
check_transports=runpy.run_path(str(D/'transport.py'))['check_transports']
root=Path(sys.argv[1]);out=Path(sys.argv[2]);image=(root/'rasters/fw9.png').resolve()
frozen=json.loads((D/'frozen.json').read_text())['cases']['fw9'];assert hashlib.sha256(image.read_bytes()).hexdigest()==frozen['sha256']
cases=[('ZIP code',None,[1275,1650],[[255,631,277,641],[282,631,314,641]],.5),
       ('ZIP code',[.15,.34,.45,.43],[383,149],[[65,70,86,80],[91,70,123,80]],.5),
       ('No. 10231X',None,[1275,1650],[[526,1560,543,1570],[553,1560,601,1570]],1.)]
receipts=[]
for query,crop,size,boxes,ratio in cases:
    a,b=boxes;assert (b[0]-a[2])/max(a[3]-a[1],b[3]-b[1])==ratio
    for limit,policy in [(math.nextafter(ratio,0.),'exceeds_limit'),(ratio,'within_limit'),(math.nextafter(ratio,math.inf),'within_limit')]:
        r=locate_text(image,query,crop=crop,max_gap_ratio=limit)
        assert r['observed_match_count']==1 and [r['width'],r['height']]==size
        m=r['matches'][0];assert m['gap_ratio']==ratio and m['gap_policy']==policy
        for word,box in zip(m['words'],boxes,strict=True):
            assert word['bbox']==[value/dim for value,dim in zip(box,size*2)]
        check_transports(image,query,limit,crop,r)
        receipts.append({'query':query,'crop':crop,'pixel_edges':boxes,'ratio':ratio,'limit':limit,'policy':policy,
                         'result':{**r,'source':'fw9.png'},'python_cli_mcp_modern_strict_legacy_equal':True})
        print(query,crop,limit,policy,flush=True)
        out.write_text(json.dumps({'version':__version__,'cases':receipts},separators=(',',':'))+'\n')
