"""KDCA public weekly bulletin collector. No invented values; fail closed on core fields."""
import argparse, json, re, sys, time
from pathlib import Path
from datetime import datetime, date, timedelta, timezone
from urllib.parse import urlencode, urlparse
from bs4 import BeautifulSoup
import requests
ROOT=Path(__file__).resolve().parents[1]; KST=timezone(timedelta(hours=9))
BASE='https://dportal.kdca.go.kr'; BOARD=BASE+'/pot/bbs/BD_selectBbsList.do?'+urlencode({'q_bbsSn':1010,'q_clsfNo':2,'q_currPage':1,'q_searchVal':'표본감시'})
TITLE=r'(20\d{2})년(?:도)?\s*감염병\s*표본감시\s*주간\s*소식지\s*(\d{1,2})\s*주차'
NUM=r'([\d,]+(?:\.\d+)?)'; METRICS={
'flu_adm':('독감','호흡기 입원','명'),'rsv_adm':('RSV','호흡기 입원','명'),'covid_adm':('코로나19','호흡기 입원','명'),'rhino_adm':('리노바이러스','호흡기 입원','명'),'hmpv_adm':('메타뉴모바이러스','호흡기 입원','명'),'adeno_adm':('아데노바이러스','호흡기 입원','명'),'para_adm':('파라인플루엔자','호흡기 입원','명'),'boca_adm':('보카바이러스','호흡기 입원','명'),'seasonal_corona_adm':('계절성 코로나바이러스','호흡기 입원','명'),'myco_adm':('마이코플라스마 폐렴균','호흡기 입원','명'),'chlamydia_adm':('클라미디아 폐렴균','호흡기 입원','명'),
'noro':('노로바이러스','장관감염 신고','명'),'rota':('로타바이러스 A형','장관감염 신고','명'),'campy':('캄필로박터균','장관감염 신고','명'),'salmonella':('살모넬라균','장관감염 신고','명'),'ecoli':('병원성대장균','장관감염 신고','명'),'entero':('엔테로바이러스','기타 신고','명'),
'ili':('독감 의심환자','외래 의심환자','명/천 명'),'hfmd':('수족구병 의심환자','외래 의심환자','명/천 명'),'hfmd_child':('수족구병 (0~6세)','외래 의심환자','명/천 명'),
'flu_pcr':('독감','호흡기 검출률','%'),'rsv_pcr':('RSV','호흡기 검출률','%'),'covid_pcr':('코로나19','호흡기 검출률','%'),'rhino_pcr':('리노바이러스','호흡기 검출률','%'),'hmpv_pcr':('메타뉴모바이러스','호흡기 검출률','%'),'adeno_pcr':('아데노바이러스','호흡기 검출률','%'),'para_pcr':('파라인플루엔자','호흡기 검출률','%'),'boca_pcr':('보카바이러스','호흡기 검출률','%'),'seasonal_corona_pcr':('계절성 코로나바이러스','호흡기 검출률','%'),
'viral_total':('바이러스성 호흡기감염 합계','감시 합계','명'),'bacterial_total':('세균성 호흡기감염 합계','감시 합계','명'),'gi_total':('장관감염증 합계','감시 합계','명'),'sari_total':('중증급성호흡기감염증','감시 합계','명')}

def detail_url(doc): return BASE+'/pot/bbs/BD_selectBbs.do?'+urlencode({'q_bbsDocNo':doc,'q_bbsSn':1010,'q_clsfNo':2})
def get_html(url):
    if urlparse(url).hostname!='dportal.kdca.go.kr': raise ValueError('Unexpected source domain')
    r=requests.get(url,timeout=(10,30),headers={'User-Agent':'InfectionWatch/1.0 (weekly public health statistics; noncommercial)'})
    r.raise_for_status()
    if urlparse(r.url).hostname!='dportal.kdca.go.kr': raise ValueError('Unexpected redirect')
    if r.encoding is None or r.encoding.lower()=='iso-8859-1': r.encoding='utf-8'
    return r.text

def discover(html):
    soup=BeautifulSoup(html,'html.parser'); found={}
    for row in soup.select('tr'):
        m=re.search(TITLE,row.get_text(' ',strip=True))
        if not m: continue
        year,week=map(int,m.groups()); candidates=set()
        for a in row.select('a,button,[onclick]'):
            if not re.search(TITLE,a.get_text(' ',strip=True)): continue
            attrs=' '.join(str(a.get(k,'')) for k in ('href','onclick','data-bbs-doc-no','data-doc-no'))
            candidates.update(re.findall(r'(?<!\d)(20\d{15})(?!\d)',attrs))
        if len(candidates)!=1:
            attrs=' '.join(str(row.get(k,'')) for k in ('onclick','data-bbs-doc-no','data-doc-no'))
            candidates.update(re.findall(r'(?<!\d)(20\d{15})(?!\d)',attrs))
        if len(candidates)!=1: raise ValueError(f'{year}-{week}: bulletin document ID ambiguous/missing')
        found[(year,week)]=detail_url(candidates.pop())
    if not found: raise ValueError('No matching bulletin rows; check listing layout')
    return sorted(found.items(),reverse=True)

def num(s):
    x=float(s.replace(',','')); return int(x) if x.is_integer() else x

def match(p,t):
    m=re.search(p,t); return num(m[1]) if m else None

def period(year,week):
    jan=date(year,1,1); first_sunday=jan-timedelta(days=(jan.weekday()+1)%7)
    start=first_sunday+timedelta(weeks=week-1); end=start+timedelta(days=6)
    return start.isoformat(),end.isoformat()

def parse(html,url,expected=None):
    soup=BeautifulSoup(html,'html.parser')
    for el in soup(['script','style']): el.decompose()
    text=re.sub(r'\s+',' ',soup.get_text(' ',strip=True)); title=re.search(TITLE,text)
    if not title: raise ValueError('No matching report title')
    year,week=map(int,title.groups())
    if expected and (year,week)!=expected: raise ValueError('Title and listing disagree')
    if not 1<=week<=53: raise ValueError('Invalid week')
    before=text[:title.start()]; published=re.findall(r'등록일시\s*:\s*(20\d{2}[-.]\d{2}[-.]\d{2})',before)
    revised=re.findall(r'수정일시\s*:\s*(20\d{2}[-.]\d{2}[-.]\d{2})',before)
    if not published: raise ValueError('Missing publication date')
    body=text[title.end():].split('첨부자료')[0]
    headings=[r'1\.\s*인플루엔자',r'2\.\s*코로나19',r'3\.\s*급성호흡기감염증',r'4\.\s*중증급성호흡기감염증',r'5\.\s*장관감염증',r'6\.\s*수족구병']
    marks=[re.search(h,body) for h in headings]
    if not all(marks) or sorted(m.start() for m in marks)!=[m.start() for m in marks]: raise ValueError('Expected six sections not found')
    sections=[body[m.end():marks[i+1].start() if i<5 else len(body)] for i,m in enumerate(marks)]
    flu,covid,ari,sari,gi,hf=sections
    result={'year':year,'week':week,'published':published[-1].replace('.','-'),'revised':revised[-1].replace('.','-') if revised else None,'source':url,'values':{}}
    v=result['values']
    def put(k,x,previous=None,yoy=None,approx=False,source=None):
        if x is None:return
        if x<0 or (METRICS[k][2]=='%' and x>100): raise ValueError(f'Invalid value: {k}')
        d={'value':x,'approx':approx}
        if previous is not None:d['previous']=previous
        if yoy is not None:d['last_year']=yoy
        if source:d['source']=source
        v[k]=d
    def series(k,section,label,unit):
        m=re.search(label+r'\s*추이\s*:\s*((?:\(\d{1,2}주\)\s*[\d,.]+\s*'+unit+r'\s*(?:→\s*)?)+)',section)
        if not m:return
        items=[(int(w),num(n)) for w,n in re.findall(r'\((\d{1,2})주\)\s*'+NUM+r'\s*'+unit,m[1])]
        if not items or items[-1][0]!=week:return
        put(k,items[-1][1],items[-2][1] if len(items)>1 else None)
        v[k]['series']=[{'week':w,'value':x} for w,x in items]
    series('ili',flu,'의사환자분율','명'); series('flu_adm',flu,'입원환자','명'); series('flu_pcr',flu,'검출률','%'); series('covid_adm',covid,'입원환자','명'); series('covid_pcr',covid,'검출률','%')
    for k,section,pattern in [('ili',flu,r'의사환자\(ILI\)\s*수는\s*'+NUM+r'명'),('flu_adm',flu,r'병원급\s*의료기관의\s*입원환자\s*수는\s*'+NUM+r'명'),('covid_adm',covid,r'병원급\s*의료기관의\s*입원환자\s*수는\s*'+NUM+r'명')]:
        x=match(pattern,section)
        if k in v and x is not None and x!=v[k]['value']:raise ValueError('Series inconsistency '+k)
        if k not in v:put(k,x)
    def total(k,section,pattern):
        m=re.search(pattern+NUM+r'명(?:으로|,)?\s*전주\s*\('+NUM+r'명\).*?(?:전년\s*동\s*기간\s*\('+NUM+r'명\)|$)',section)
        if m:put(k,num(m[1]),num(m[2]),num(m[3]) if m[3] else None)
        else:put(k,match(pattern+NUM+r'명',section))
    total('viral_total',ari,r'\(바이러스성\)\s*급성호흡기감염증\s*입원환자\s*수\s*'); total('bacterial_total',ari,r'\(세균성\)\s*급성호흡기감염증\s*입원환자\s*수\s*'); total('gi_total',gi,r'장관감염증\s*환자는\s*');total('sari_total',sari,r'중증급성호흡기감염증\s*입원환자\s*수\s*')
    for k,pat in [('hfmd',r'수족구병\s*의사환자분율은\s*'+NUM+r'명\s*\([^)]*\)으로\s*전주\s*\('+NUM+r'명\)'),('entero',r'엔테로바이러스감염증\s*환자는\s*'+NUM+r'명으로\s*전주\s*\('+NUM+r'명\)')]:
        m=re.search(pat,hf)
        if m:put(k,num(m[1]),num(m[2]))
    put('hfmd_child',match(r'0\s*[-~–]\s*6세\s*'+NUM+r'명',hf))
    virus_names={'rhino':r'리노바이러스','rsv':r'호흡기세포융합\s*바이러스','hmpv':r'메타뉴모바이러스','adeno':r'아데노바이러스','para':r'파라인플루엔자(?:바이러스)?','boca':r'보카바이러스','seasonal_corona':r'사람코로나바이러스|계절성\s*코로나바이러스'}
    admission,_,detection=ari.partition('의원급 병원체 감시')
    virus_part,_,bact_part=admission.partition('(세균성)')
    for k,pat in virus_names.items():
        pct=match(r'(?:'+pat+r')\s*'+NUM+r'\s*%',virus_part)
        if pct is not None and 'viral_total' in v:put(k+'_adm',round(v['viral_total']['value']*pct/100),approx=True)
        put(k+'_pcr',match(r'(?:'+pat+r')\s*'+NUM+r'\s*%',detection))
    for k,pat in [('myco_adm',r'마이코플라스마\s*폐렴균'),('chlamydia_adm',r'클라미디아\s*폐렴균')]:
        pct=match(pat+r'\s*'+NUM+r'%',bact_part)
        if pct is not None and 'bacterial_total' in v:put(k,round(v['bacterial_total']['value']*pct/100),approx=True)
    gp=gi.split('병원체 감시')[0]; bshare=match(r'세균\s*'+NUM+r'%',gp); vshare=match(r'바이러스\s*'+NUM+r'%',gp)
    bp=gp.split('(세균성)')[-1].split('(바이러스성)')[0]; vp=gp.split('(바이러스성)')[-1]
    for k,pat,group,share in [('campy','캄필로박터균',bp,bshare),('salmonella','살모넬라균',bp,bshare),('ecoli','병원성대장균',bp,bshare),('noro','노로바이러스',vp,vshare),('rota',r'그룹\s*A형\s*로타바이러스',vp,vshare)]:
        pct=match(pat+r'\s*'+NUM+r'%',group)
        if pct is not None and share is not None and 'gi_total' in v:
            put(k,round(v['gi_total']['value']*share*pct/10000),approx=True)
            m=re.search(pat+r'\)\s*전주\s*대비\s*'+NUM+r'%\s*(증가|감소)',group)
            if m:v[k]['change']=num(m[1])*(1 if m[2]=='증가' else -1)
    required={'ili','flu_adm','covid_adm','flu_pcr','covid_pcr','viral_total','bacterial_total','gi_total','sari_total','hfmd','entero'}
    if required-v.keys():raise ValueError('Core metrics missing: '+','.join(sorted(required-v.keys())))
    return result

def merge(old,new):
    if old:
        for k,entry in old['values'].items():
            if entry.get('source') and not entry.get('approx') and (k not in new['values'] or new['values'][k].get('approx')):
                new['values'][k]=entry
    return new

def atomic(path,text):
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(text,encoding='utf-8');tmp.replace(path)

def render(data):
    template=(ROOT/'site/template.html').read_text(encoding='utf-8')
    locales={lang:json.loads((ROOT/'site/locales'/f'{lang}.json').read_text(encoding='utf-8'))
             for lang in ('ko','en','ja','zh-CN')}
    app=(ROOT/'site/app.js').read_text(encoding='utf-8')
    if re.search(r'</script',app,re.I): raise ValueError('Unexpected closing script tag in application source')
    assets={
        '__DATA_JSON__':json.dumps(data,ensure_ascii=False).replace('<','\\u003c'),
        '__I18N_JSON__':json.dumps(locales,ensure_ascii=False).replace('<','\\u003c'),
        '__APP_JS__':app,
    }
    for marker in assets:
        if template.count(marker)!=1: raise ValueError(f'Missing or ambiguous placeholder: {marker}')
    # All assets are embedded so the deployed/downloaded HTML stays self-contained.
    rendered=re.sub(r'__(?:DATA_JSON|I18N_JSON|APP_JS)__',lambda m:assets[m[0]],template)
    atomic(ROOT/'site/index.html',rendered)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--render-only',action='store_true');args=parser.parse_args()
    path=ROOT/'site/data.json';data=json.loads(path.read_text(encoding='utf-8'))
    if args.render_only:render(data);return
    now=datetime.now(KST).isoformat(timespec='seconds'); data['last_checked']=now
    try:
        found=discover(get_html(BOARD)); old={(r['year'],r['week']):r for r in data['reports']}
        if found[0][0]<max(old):raise ValueError('Listing returned an older week than stored data')
        pending=[(key,url) for i,(key,url) in enumerate(found[:12]) if i<2 or key not in old]
        for key,url in pending:
            report=parse(get_html(url),url,key); old[key]=merge(old.get(key),report);time.sleep(1)
        data['reports']=sorted(old.values(),key=lambda x:(x['year'],x['week']),reverse=True)[:104]
        data['status']='ok';data['last_success']=now
    except Exception as e:
        data['status']='error';print(f'Collection failed; previous verified data retained: {type(e).__name__}: {e}',file=sys.stderr)
    atomic(path,json.dumps(data,ensure_ascii=False,indent=2)+'\n');render(data)
    if data['status']=='error':sys.exit(2)
if __name__=='__main__':main()
