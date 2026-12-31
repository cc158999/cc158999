"""Rebuild both activity panels from GitHub's public contribution calendar."""
import sys,re,datetime,urllib.request,xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days={}
    def handle_starttag(self,tag,attributes):
        a=dict(attributes)
        if 'data-date' in a and 'data-level' in a:
            self.days[datetime.date.fromisoformat(a['data-date'])]=int(a['data-level'])

def route(points):
    path=[(-1,3)]
    for x in sorted(set(x for x,y in points)):
        ys=sorted(y for u,y in points if u==x)
        a,b=path[-1]
        if abs(b-ys[-1])<abs(b-ys[0]):ys.reverse()
        path.extend((i,b) for i in range(a+1,x+1))
        for y in ys:
            while b!=y:
                b+=1 if b<y else -1
                path.append((x,b))
    return path

def panel(theme,days,total):
    dark=theme=='dark'
    bg,ink,sub,accent,empty,head=('#0b1520','#eff8ff','#a0b9c9','#74dfff','#1b2d40','#ffcf75') if dark else ('#eef5fa','#112435','#405a72','#06789d','#d6e3ec','#d06913')
    colors=[empty,'#285070','#287ba2','#45b9d9','#8cefff'] if dark else [empty,'#a6d5ed','#64b5dc','#2289bc','#005c91']
    start=min(days)
    start-=datetime.timedelta(days=(start.weekday()+1)%7)
    cells={divmod((date-start).days,7):level for date,level in days.items()}
    points={xy for xy,v in cells.items() if v}
    path=route(points)
    assert points.issubset(set(path))
    gap=888/(max(x for x,y in cells))
    def pos(x,y):return (29+x*gap,77+y*17)
    styles=[]
    x,y=path[-1]
    path.extend((i,y) for i in range(x+1,max(c[0] for c in cells)+3))
    body=[]
    frames=[]
    for i,(x,y) in enumerate(path):
        a,b=pos(x,y)
        frames.append(f'{i*84/len(path):.3f}%{{transform:translate({a:.2f}px,{b}px)}}')
    frames.append(f'100%{{transform:translate({a:.2f}px,{b}px)}}')
    styles+=['@keyframes walk{'+''.join(frames)+'}', '@keyframes hide{0%,89%{opacity:1}90%,100%{opacity:0}}']
    for (x,y),v in cells.items():
        a,b=pos(x,y)
        rect=f'<rect x="{a:.2f}" y="{b}" width="13" height="13" rx="3"'
        body.append(rect+f' fill="{empty}"/>')
        if v:
            t=path.index((x,y))*84/len(path)
            name=f'd{x}r{y}'
            styles.append(f'@keyframes {name}{{0%,{t:.3f}%{{opacity:1}}{t+.2:.3f}%,91%{{opacity:0}}100%{{opacity:1}}}}')
            body.append(rect+f' fill="{colors[v]}" style="animation:{name} 12s linear infinite"/>')
    body.append('<g class="snake" style="animation:hide 12s linear infinite" clip-path="url(#field)">')
    for i in range(7,-1,-1):
        c=head if i==0 else accent
        body.append(f'<g style="animation:walk 12s linear {i*10.08/len(path):.4f}s infinite both"><rect width="13" height="13" rx="4" fill="{c}" opacity="{1-i*.1:.2f}"/>')
        if not i:body.append(f'<path stroke="{bg}" stroke-width="2" d="M5 4v3 M9 4v3"/>')
        body.append('</g>')
    body.append('</g>')
    ocean=(ROOT/'scripts/ocean.txt').read_text()
    if not dark:
        ocean=ocean.replace('#d7e6f1','#234563').replace('#afccdf','#416c8a').replace('#e9f5ff','#143857').replace('#7898ad','#467693')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="328" viewBox="0 0 960 328" font-family="Menlo,Consolas,monospace">
<title>GitHub contributions · {total} · {max(days)}</title>
<defs><clipPath id="field"><rect x="26" y="74" width="910" height="123"/></clipPath></defs>
<rect width="960" height="328" rx="16" fill="{bg}"/>
<text x="28" y="40" font-size="17" fill="{accent}">$ git log --graph</text>
<text x="932" y="40" text-anchor="end" font-size="16" fill="{ink}">{total} contributions · 12 months</text>
<path d="M28 57H932 M28 212H932" stroke="{sub}" opacity=".25"/>
<style>{''.join(styles)}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}.snake{{display:none}}}}</style>
{''.join(body)}
{ocean}</svg>'''

def main():
    if len(sys.argv)>1: data=Path(sys.argv[1]).read_text()
    else:
        req=urllib.request.Request('https://github.com/users/cc158999/contributions',headers={'Accept-Language':'en-US','User-Agent':'Aifeng-profile'})
        data=urllib.request.urlopen(req,timeout=30).read().decode()
    calendar=Calendar()
    calendar.feed(data)
    count=re.search(r'([0-9,]+)\s+contributions?\s+in the last year',data)
    if not count or not 360<=len(calendar.days)<=373:raise ValueError('Unexpected GitHub calendar. Existing assets retained.')
    for theme in ('light','dark'):
        source=panel(theme,calendar.days,count.group(1))
        ET.fromstring(source)
        (ROOT/f'assets/activity-{theme}.svg').write_text(source)
    print(min(calendar.days),max(calendar.days),len(calendar.days),count.group(1))
if __name__=='__main__':main()
