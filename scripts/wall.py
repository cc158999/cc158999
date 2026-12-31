"""Build only from public issues. Never run or render submitted Markdown."""
import os, re, json, html, unicodedata, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OWNER = 'cc158999'
LABEL = 'wall-approved'
COLORS = {
    'cyan': ('#74dfff', '#0075a0', '#06789d', '#0b1520', '#eef5fa'),
    'lemon': ('#ffe35a', '#806000', '#806000', '#1b1910', '#fff9df'),
    'matrix': ('#65f8ad', '#08724b', '#08724b', '#0a1b16', '#eaf9f1'),
    'violet': ('#c3a4ff', '#6744b1', '#6744b1', '#171329', '#f4efff'),
}
QUERY = """query($cursor:String){
 repository(owner:"cc158999",name:"cc158999"){
 issues(first:50,after:$cursor,states:OPEN,orderBy:{field:CREATED_AT,direction:DESC}){
 pageInfo{hasNextPage endCursor}
 nodes{number title lastEditedAt author{login}
 labels(first:20){nodes{name}}
 timelineItems(last:20,itemTypes:[LABELED_EVENT]){nodes{
 ... on LabeledEvent{createdAt label{name} actor{login}}}}}}}}"""

def issues():
    cursor = None
    while True:
        request = urllib.request.Request('https://api.github.com/graphql',
            data=json.dumps(dict(query=QUERY, variables={'cursor':cursor})).encode(),
            headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'], 'Content-Type':'application/json'})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        if data.get('errors'):
            raise RuntimeError('Cannot read issue history')
        page = data['data']['repository']['issues']
        yield from page['nodes']
        if not page['pageInfo']['hasNextPage']:
            return
        cursor = page['pageInfo']['endCursor']

def clean(text, limit=64):
    out = ''
    for c in ' '.join(text.split()):
        if unicodedata.category(c).startswith('C'):
            continue
        limit -= 2 if unicodedata.east_asian_width(c) in ('W','F') else 1
        if limit < 0:
            return out+'…'
        out += c
    return out

def select(items, lock=''):
    theme = lock if lock in COLORS else None
    rows = []
    for issue in items:
        title = issue['title'].strip()
        if not theme and title in {'term:theme:'+k for k in COLORS}:
            theme = title.split(':')[-1]
        if len(rows)==5 and theme:
            break
        if not title.startswith('term:sign |') or len(rows)==5:
            continue
        if not any(x['name']==LABEL for x in issue['labels']['nodes']):
            continue
        event = next((e for e in reversed(issue['timelineItems']['nodes'])
                      if e and (e.get('label') or {}).get('name')==LABEL),None)
        if not event or (event.get('actor') or {}).get('login')!=OWNER:
            continue
        if issue['lastEditedAt'] and issue['lastEditedAt']>=event['createdAt']:
            continue
        text = clean(title.split('|',1)[1])
        if text and issue['author']:
            rows.append((issue['number'],clean(issue['author']['login'],18),text))
    return theme or 'cyan',rows

def wall(theme, rows, dark):
    c = COLORS[theme]
    accent,bg = (c[0],c[3]) if dark else (c[1],c[4])
    ink,dim = ('#eaf4ff','#a6b5c8') if dark else ('#1c3044','#506575')
    height=73+max(1,len(rows))*39
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" font-family="Menlo,Consolas,monospace" font-size="17">',
           f'<rect width="960" height="{height}" rx="16" fill="{bg}"/>',
           f'<text x="28" y="36" fill="{accent}">$ tail -5 /var/log/wall</text>',
           f'<text x="931" y="36" fill="{dim}" text-anchor="end">theme / {theme}</text>',
           f'<path d="M28 54H932" stroke="{dim}" opacity=".3"/>']
    if not rows:
        parts.append(f'<text x="28" y="89" fill="{dim}">_　还没有留言，来打个招呼吧。</text>')
    for i,(number,user,text) in enumerate(rows):
        y=85+39*i
        parts.append(f'<text y="{y}"><tspan x="28" fill="{dim}">#{number}</tspan><tspan x="114" fill="{accent}">@{html.escape(user)}</tspan><tspan x="333" fill="{ink}">{html.escape(text)}</tspan></text>')
    return ''.join(parts)+'</svg>'

def render(theme,rows):
    palette=COLORS[theme]
    result={}
    for mode in ['dark','light']:
        dark=mode=='dark'
        result['wall-'+mode+'.svg']=wall(theme,rows,dark)
        for name in ['terminal','maskable','piki','activity']:
            filename=f'{name}-{mode}.svg'
            text=(ROOT/'scripts/base'/filename).read_text()
            for old,new in zip(COLORS['cyan'],palette):
                text=text.replace(old,new)
            # Tint calendar levels without changing the product and stack icons.
            if name=='activity' and theme!='cyan':
                tint=palette[0 if dark else 1]
                for k,color in enumerate(['#285070','#287ba2','#45b9d9','#8cefff'] if dark else ['#a6d5ed','#64b5dc','#2289bc','#005c91']):
                    text=text.replace('fill="'+color+'"',f'fill="{tint}" fill-opacity="{[.32,.53,.76,1][k]}"')
            result[filename.replace("activity-", "contributions-")]=text
    for svg in result.values():
        ET.fromstring(svg)
    return result

if __name__=='__main__':
    for name,svg in render(*select(issues(),os.getenv('THEME_LOCK',''))).items():
        (ROOT/'assets'/name).write_text(svg)
