"""Freeze manually annotated raster controls; source PDFs are not redistributed."""
import argparse, hashlib, io, json
from pathlib import Path
import fitz
from PIL import Image

SOURCES={
 'cdc.pdf':('https://stacks.cdc.gov/view/cdc/160960/cdc_160960_DS1.pdf','CDC/NIOSH federal blank questionnaire, page 183, technical mine survey'),
 'ignet.pdf':('https://www.ignet.gov/sites/default/files/files/12_Developing_and_Using_Questionnaires.pdf','GAO federal questionnaire handbook, page 120, blank example'),
 'nih.pdf':('https://epi.grants.cancer.gov/asa24/resources/asa24-2020-researcher-instructions.pdf','NIH/NCI public researcher instructions, page 12, example software screenshot'),
 'ad3003.pdf':('https://www.nfc.usda.gov/Publications/forms/ad3003.pdf','USDA/NFC federal blank software change request, page 1, section 13 only'),
 'fda.pdf':('https://www.fda.gov/media/128420/download','FDA federal eSubmitter checklist page 1: ordinary text/bullets, no marked outlines')}

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(x,ys,texts,kind='square',w=14,h=14,end=760):
    assert len(ys)==len(texts)
    result=[]
    for y,t in zip(ys,texts):
        if isinstance(t,tuple): text,complete=t
        else:text,complete=t,True
        result.append(dict(box=[x,y,x+w,y+h],label_box=[x+w+1,y-3,end,y+h+4],text=text,state='empty',kind=kind,complete=complete))
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('output',type=Path);ap.add_argument('manifest',type=Path);a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    manifest={'sources':{n:{'url':u,'description':d,'sha256':digest(a.source/n),'rights':'US federal government publication; no source raster redistribution'} for n,(u,d) in SOURCES.items()},'cases':[]}
    def pdfcase(id,source,page,crop,truth,negative=False,scale=2):
        # Coordinates manually annotated on 1.5x preview; render independently at 3x.
        p=fitz.open(a.source/source)[page-1];m=p.get_pixmap(matrix=fitz.Matrix(1.5*scale,1.5*scale),alpha=False)
        im=Image.frombytes('RGB',(m.width,m.height),m.samples).crop(tuple(int(v*scale) for v in crop));path=a.output/(id+'.png');im.save(path)
        convert=lambda b:[round((v-crop[i%2])*scale,3) for i,v in enumerate(b)]
        truth=[{**t,'box':convert(t['box']),'label_box':convert(t['label_box']) if t.get('label_box') else None} for t in truth]
        record(id,source,im,path,truth,negative,{'page':page,'crop_preview_px':crop,'render_scale':1.5*scale})
    def record(id,source,im,path,truth,negative,recipe):
        manifest['cases'].append(dict(id=id,source=source,category='public' if source.endswith('.pdf') else 'controlled-browser',size=list(im.size),sha256=digest(path),negative=negative,recipe=recipe,truth=truth))
    cdc=rows(537,[380,414,448,482,516,550,569,588,607,627,646],[("Belt-worn self-contained-self-",False),("Cached self-contained-self-",False),("Filter self-rescuers (FSRs) (e.g.,",False),("Stationary emergency refuge",False),("Mobile emergency refuge",False),"Sealing materials","Cached water/food supplies","First aid kits","Defibrillator","None of the above","Other (Please specify):"],end=761)+rows(537,[770,789,807,825,844,862,881,900],["Lifelines","Directional lifelines","Signage","Colored reflectors","Lighting","Strobe lights","None of the above","Other (Please specify):"],end=758)
    pdfcase('cdc-right','cdc.pdf',183,[477,292,780,954],cdc)
    ga=rows(264,[322,358,394,430,467,503],["Unable to work","Laid off work","No steady employment","Loss of second family income","Unusual medical expenses","Divorce"],w=16,h=16,end=720)
    pdfcase('gao-list','ignet.pdf',120,[206,278,730,535],ga)
    # Same page lower grid has boxes in two columns BELOW their heading and no adjacent right labels; abstain from row-label claim.
    grid=rows(521,[576,612,648,684,721,757],['']*6,w=17,h=18,end=543)+rows(671,[574,610,646,682,719,755],['']*6,w=17,h=18,end=705)
    for t in grid:t['label_box']=None
    pdfcase('gao-grid','ignet.pdf',120,[207,538,731,789],grid,True)
    uleft=rows(49,[494,519,539,559,579,600,620,640,667,694,714,734,758],[("401K, CATCH-UP, ROTH PLAN CODES –",False),"ACCOUNTING – COMPLETE SECTION B","EMPLOYEE PERSONAL PAGE (EPP)","EMPOWHR – COMPLETE SECTION C","EPIC","FUNDS CONTROL SYSTEM (FUND)","GOVTA – COMPLETE SECTION D",("NEW ALLOWANCE / BONUS / AWARD –",False),("NEW FLEXIBLE SPENDING ACCOUNT (FSA) –",False),"NEW PAY PLAN / BAND – COMPLETE SECTION G","PAYCHECK8",("POSITION MANAGEMENT SYSTEM (PMSO) –",False),("SPPS PAYMENTS – ATTACH SCREENSHOTS OF",False)],w=15,h=15,end=307)
    umid=rows(310,[494,519,546,571,620,640,661,686],[("CENTRALIZED ENROLLMENT CLEARINGHOUSE",False),("DIRECT PREMIUM REMITTANCE SYSTEM (DPRS) –",False),("DIRECT PREMIUM REMITTANCE SYSTEM (DPRW) –",False),("TRIBAL INSURANCE PROCESSING SYSTEM (TIPS) –",False),"PIV / MFA – COMPLETE SECTION L","SECUREALL (SALL)",("SECURE FILE TRANSFER PROTOCOL (SFTP) –",False),("WEB SECURITY ENTRY AND TRACKING",False)],w=15,h=15,end=576)
    uright=rows(581,[493,519,545,569,592,714],[("INSIGHT – PLEASE NOTE THAT NFC DOES NOT",False),"REPORTING CENTER – COMPLETE SECTION N",("TABLE MANAGEMENT SYSTEM (TMGT) –",False),"ROM","EOPF – CHECK APPROPRIATE FORM(S)","OTHER REQUEST – PLEASE INDICATE BELOW"],w=15,h=15,end=870)+rows(604,[612,633,653,673,694],["SF50","SF2809","SF2810","TSP1","TSP1C"],w=15,h=15,end=870)
    deadline=rows(331,[760],["YES"],w=15,h=15,end=385)+rows(385,[760],["NO"],w=15,h=15,end=426)
    pdfcase('usda-three-columns','ad3003.pdf',1,[38,469,872,788],uleft+umid+uright+deadline)
    # NIH embedded screenshot: use original pixels (no upsampling). Help '?' icons are not part of label truth.
    pdf=fitz.open(a.source/'nih.pdf');im=Image.open(io.BytesIO(pdf.extract_image(45)['image'])).convert('RGB');crop=(244,468,573,790);im=im.crop(crop);path=a.output/'nih-ui.png';im.save(path)
    ni=rows(259,[485,498,512,526,539,553,567],["Private practitioner","Government agency","University/college researcher","University/college student","Managed care organization","Contractor","Other"],w=10,h=10,end=440)+rows(259,[608,621,634,647,660],["Research","Teaching","Clinical practice","Demonstration or testing","Other"],kind='circle',w=10,h=10,end=410)+rows(259,[701,715,729,743,757,771],["Location","Ate With","Source","TV/Computer Use","Supplements","Respondent Nutrition Report"],w=10,h=10,end=426)
    ni[12]['state']='marked'
    for t in ni:
        for k in ('box','label_box'):t[k]=[v-crop[i%2] for i,v in enumerate(t[k])]
    record('nih-ui','nih.pdf',im,path,ni,False,{'page':12,'xref':45,'crop_native_px':list(crop)})
    pdfcase('fda-bullets','fda.pdf',1,[102,222,815,967],[],True,scale=1)
    for b in json.loads((a.output/'browser-truth.json').read_text()):
        path=a.output/(b['id']+'.png');im=Image.open(path);truth=b['truth']
        for t in truth:t['complete']=True
        # Table is a challenge, not a negative: actual intended label exists, but column text is distracting.
        neg=b['negative'] and b['id']!='browser-table'
        if neg:
            for t in truth:t['label_box']=None;t['text']=''
        record(b['id'],'browser-controlled',im,path,truth,neg,{'dom_truth_only':True})
    a.manifest.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':main()
