"""Check evidence integrity, source links and review completion labels."""
from pathlib import Path
import sys
_PROJECT_ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'pyproject.toml').is_file() and (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(_PROJECT_ROOT / 'agent/lib'))
from project_paths import ROOT as PROJECT_ROOT, LITERATURE_INVENTORY, FIGURE_MANIFEST, publish_literature_metadata
import json
import re
import math
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT=PROJECT_ROOT
OUT=ROOT/'docs/site/literature'
class Document(HTMLParser):
    def __init__(self):super().__init__();self.ids=[];self.links=[];self.images=[];self.classes=Counter()
    def handle_starttag(self,tag,attributes):
        attributes=dict(attributes)
        self.classes.update(attributes.get('class','').split())
        if tag=='img':self.images.append(attributes)
        if 'id' in attributes:self.ids.append(attributes['id'])
        self.links.extend(attributes[k] for k in ('href','src') if k in attributes)
errors=[]
documents={}
for path in OUT.glob('*.html'):
    document=Document();document.feed(path.read_text(encoding='utf-8'));documents[path.name]=document
    duplicates=[k for k,v in Counter(document.ids).items() if v>1]
    if duplicates:errors.append(f'{path.name}: duplicate IDs {duplicates}')
for name,document in documents.items():
    for link in document.links:
        if link.startswith(('https:','http:','file:')):continue
        file,_,anchor=link.partition('#');file=file.split('?',1)[0];target=(OUT/file) if file else OUT/name
        if not target.exists():errors.append(f'{name}: missing {link}');continue
        target_doc=documents.get(target.name) if target.parent==OUT else None
        if anchor and target_doc and anchor not in target_doc.ids:errors.append(f'{name}: missing anchor {link}')
inventory=json.loads((LITERATURE_INVENTORY).read_text(encoding='utf-8'))
available={x['id'] for x in inventory if x['status']=='Report available'}
record_ids={'la-upahem','article-02'}
for path in (ROOT/'research/literature/analyses').glob('article-*.json'):
    record=json.loads(path.read_text(encoding='utf-8'));identity=record['id'];record_ids.add(identity)
    pages=next(x['pages'] for x in inventory if x['id']==identity)
    for kind in ('figures','tables'):
        ids=[str(x['id']) for x in record[kind]]
        if len(ids)!=len(set(ids)):errors.append(f'{identity}: duplicate {kind} records')
        for item in record[kind]:
            if not 1<=item['page']<=pages:errors.append(f'{identity}: invalid {kind} source page')
            fields=('caption','explanation','data') if kind=='figures' else ('title','summary')
            for field in fields:
                if any(not item.get(field,{}).get(lang,'').strip() for lang in ('en','fa')):
                    errors.append(f'{identity}: missing bilingual {kind} {field}')
    for question in ('importance','contribution','employment','baseline'):
        answer=record['role'].get(question,{})
        if not answer.get('en') or not answer.get('fa') or not answer.get('pages'):errors.append(f'{identity}: incomplete role answer {question}')
    def check_citations(value):
        if isinstance(value,dict):
            for k,v in value.items():
                if k=='pages' and isinstance(v,list):
                    if any(not isinstance(n,int) or not 1<=n<=pages for n in v):errors.append(f'{identity}: citation outside PDF {v}')
                else:check_citations(v)
        elif isinstance(value,list):
            for v in value:check_citations(v)
    check_citations(record)
for identity in available:
    if 'research-role' not in documents[f'{identity}.html'].ids:errors.append(f'{identity}: missing project-role section')
manifest=json.loads((FIGURE_MANIFEST).read_text(encoding='utf-8'))
figure_count=0
if documents['index.html'].classes['card-image']!=len(inventory):errors.append('Landing: missing article card images')
for identity in available:
    document=documents[f'{identity}.html'];expected=len(manifest[identity]['views'])
    figure_count+=expected
    for class_name in ('figure-card','reading-guide','figure-explanation','enlarge-figure'):
        if document.classes[class_name]!=expected:errors.append(f'{identity}: incomplete {class_name} presentation')
    if 'figure-jump' not in document.ids:errors.append(f'{identity}: missing figure navigator')
    for img in document.images:
        if '<' in img.get('alt',''):errors.append(f'{identity}: markup inside image alt text')
if available!=record_ids:errors.append('Landing status does not match available report records')
visuals=json.loads((ROOT/'research/literature/analyses/visuals.json').read_text(encoding='utf-8'))
if set(visuals)!=available:errors.append('Architecture/chart coverage does not match reports')
chart_count=0
for identity,visual in visuals.items():
    document=documents[f'{identity}.html']
    for anchor in ('architecture-map','metric-charts'):
        if anchor not in document.ids:errors.append(f'{identity}: missing {anchor}')
    if document.classes['architecture-flow']!=1:errors.append(f'{identity}: missing architecture diagram')
    charts=visual['charts'];chart_count+=len(charts)
    if document.classes['metric-chart']!=len(charts):errors.append(f'{identity}: chart count mismatch')
    if document.classes['chart-row']!=sum(len(c['rows']) for c in charts):errors.append(f'{identity}: chart row count mismatch')
    def check_pair(value):
        if not isinstance(value,list) or len(value)!=2 or not all(isinstance(s,str) and s.strip() for s in value):
            errors.append(f'{identity}: incomplete bilingual visual label')
    architecture=visual['architecture']
    for node in architecture['nodes']:check_pair(node)
    if len(architecture.get('details',[]))!=len(architecture['nodes']):errors.append(f'{identity}: incomplete node details')
    for detail in architecture.get('details',[]):check_pair(detail)
    for class_name in ('architecture-node','architecture-detail'):
        if document.classes[class_name]!=len(architecture['nodes']):errors.append(f'{identity}: incomplete {class_name}')
    check_pair(architecture['note'])
    if not charts:check_pair(visual.get('unavailable'))
    pages=next(x['pages'] for x in inventory if x['id']==identity)
    for item in [architecture,*charts]:
        if not item.get('pages') or any(not isinstance(p,int) or not 1<=p<=pages for p in item['pages']):
            errors.append(f'{identity}: invalid visual source pages')
    for chart in charts:
        for field in ('title','unit','note'):check_pair(chart[field])
        for field in ('value_unit','delta_unit'):check_pair(chart[field])
        if chart['kind'] not in ('comparison','distribution','metrics'):errors.append(f'{identity}: invalid chart kind')
        if chart['direction'] not in ('higher','lower',None):errors.append(f'{identity}: invalid chart direction')
        if chart['direction'] and (not isinstance(chart['reference'],int) or not 0<=chart['reference']<len(chart['rows'])):
            errors.append(f'{identity}: invalid reference row')
        if not chart['rows']:errors.append(f'{identity}: empty chart')
        for row in chart['rows']:
            check_pair(row[:2])
            if len(row)!=3 or not isinstance(row[2],(int,float)) or not math.isfinite(row[2]):
                errors.append(f'{identity}: nonnumeric chart value')
result={'available_reports':len(available),'inventoried_articles':len(inventory),'figure_views':figure_count,'architecture_diagrams':len(visuals),'metric_charts':chart_count,'pending_articles':len(inventory)-len(available),'errors':errors,'status':'PASS' if not errors else 'FAIL'}
(ROOT/'reports/literature/site_validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
if errors:raise SystemExit(1)
