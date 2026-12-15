"""Atualiza apenas os dois SVGs. README nunca é lido nem alterado."""
import json
import math
import os
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
USER = os.getenv('GITHUB_REPOSITORY_OWNER', 'henriqueanthonycs')
TOKEN = os.getenv('GITHUB_TOKEN')
BG = '#0A101C'
BORDER = '#164D73'
INK = '#A6E3FF'
MUTED = '#7399BA'
GOLD = '#00BFFF'
BLUE = '#00BFFF'


def api(path, params=None, empty_repo=False):
    url = 'https://api.github.com' + path + ('?' + urlencode(params) if params else '')
    last = None
    for token in ([TOKEN, None] if TOKEN else [None]):
        headers = {'Accept':'application/vnd.github+json','User-Agent':'profile-panels','X-GitHub-Api-Version':'2022-11-28'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        for attempt in range(3):
            try:
                with urlopen(Request(url, headers=headers), timeout=30) as response:
                    return json.load(response)
            except HTTPError as exc:
                if exc.code == 409 and empty_repo:
                    return []
                last = RuntimeError(f'{path}: HTTP {exc.code} — {exc.read(500).decode("utf-8", "replace")}')
                if exc.code in (429,500,502,503,504) and attempt < 2:
                    time.sleep(2**attempt)
                    continue
                break
            except (URLError, TimeoutError) as exc:
                last = RuntimeError(f'{path}: {exc}')
                if attempt < 2:
                    time.sleep(2**attempt)
    raise last


def pages(path, empty_repo=False, **params):
    page=1
    while True:
        items=api(path,dict(params,per_page=100,page=page),empty_repo=empty_repo)
        if not isinstance(items,list):
            raise RuntimeError(f'Resposta inesperada em {path}')
        yield from items
        if len(items)<100:
            return
        page+=1


def collect():
    u=quote(USER,safe='')
    profile=api('/users/'+u)
    repos=[r for r in pages('/users/'+u+'/repos',type='owner') if not r.get('private')]
    projects=[r for r in repos if not r.get('fork') and r['name'].casefold()!=USER.casefold()]
    counts=Counter()
    for r in projects:
        path='/repos/'+u+'/'+quote(r['name'],safe='')
        langs=api(path+'/languages')
        counts.update(k for k,v in langs.items() if v>0)
    # Busca direta nas branches padrão dos próprios repositórios públicos.
    # Exclui commits de outros autores e evita contar o mesmo SHA duas vezes.
    shas=set()
    for r in repos:
        path='/repos/'+u+'/'+quote(r['name'],safe='')+'/commits'
        for c in pages(path,empty_repo=True,author=USER):
            shas.add(c['sha'])
    return counts,len(projects),profile['public_repos'],len(shas)


def text(x,y,s,size=12,fill=INK,anchor='start',weight='normal',font='Arial, sans-serif'):
    return f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{escape(str(s))}</text>'


def base(title,sub):
    return ['<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" viewBox="0 0 480 360" role="img">',f'<title>{escape(title)}</title>',f'<rect x="1" y="1" width="478" height="358" rx="8" fill="{BG}" stroke="{BORDER}"/>',text(20,24,sub,10,GOLD,weight='bold',font='monospace'),text(20,50,title,23,INK,font='Georgia, serif'),f'<path d="M20 62H460" stroke="{BORDER}"/>']


def finish(p):
    return '\n'.join(p+['</svg>'])+'\n'


def radar(names,counts,total):
    p=base('Mapa de linguagens','FIG. 01 / PRESENÇA NOS PROJETOS')
    if not names:
        p.append(text(240,190,'Aguardando consulta ao GitHub' if total is None else 'Nenhuma linguagem detectada',15,MUTED,'middle'))
        return finish(p)
    if len(names)<3 or len(names)>8:
        # Barras para casos em que o radar não seria legível. Nenhuma linguagem omitida.
        height=max(360,110+28*len(names))
        p[0]=p[0].replace('height="360"','height="'+str(height)+'"').replace('0 0 480 360','0 0 480 '+str(height))
        p[2]=p[2].replace('height="358"','height="'+str(height-2)+'"')
        for i,n in enumerate(names):
            y=80+i*28
            f=counts[n]/total
            p.append(text(20,y+12,n,11,INK))
            p.append(f'<rect x="155" y="{y}" width="250" height="14" rx="3" fill="{BORDER}"/>')
            p.append(f'<rect x="155" y="{y}" width="{250*f:.2f}" height="14" rx="3" fill="{BLUE}"/>')
            p.append(text(460,y+12,f'{f:.0%}',11,GOLD,'end'))
        p.append(text(240,height-25,f'{total} projetos públicos autorais · sem forks',11,MUTED,'middle'))
        p.append(text(240,height-10,'Percentual de projetos com a linguagem · não proficiência',10,MUTED,'middle'))
        return finish(p)
    cx,cy,r=240,190,89
    def pt(i,f):
        a=-math.pi/2+2*math.pi*i/len(names)
        return cx+r*f*math.cos(a),cy+r*f*math.sin(a)
    def poly(vals):
        return ' '.join(f'{x:.2f},{y:.2f}' for i,v in enumerate(vals) for x,y in [pt(i,v)])
    for level in range(1,6):
        p.append(f'<polygon points="{poly([level/5]*len(names))}" fill="none" stroke="{BORDER}"/>')
    for i,n in enumerate(names):
        x,y=pt(i,1)
        p.append(f'<line x1="{cx}" y1="{cy}" x2="{x}" y2="{y}" stroke="{BORDER}"/>')
        x,y=pt(i,1.21)
        anchor='middle' if abs(x-cx)<10 else ('start' if x>cx else 'end')
        label=f'{counts.get(n,0)/total:.0%}' if total else '—'
        p.extend([text(x,y,n,11,INK,anchor),text(x,y+13,label,10,GOLD,anchor)])
    if total:
        vals=[counts.get(n,0)/total for n in names]
        p.append(f'<polygon points="{poly(vals)}" fill="{BLUE}" fill-opacity=".24" stroke="{BLUE}" stroke-width="2"/>')
        for i,v in enumerate(vals):
            x,y=pt(i,v)
            p.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3.5" fill="{BLUE}"/>')
    p.append(text(240,325,f'{total} projetos públicos autorais · sem forks' if total is not None else 'Aguardando primeira atualização',11,MUTED,'middle'))
    p.append(text(240,341,'Percentual de projetos com a linguagem · não proficiência',10,MUTED,'middle'))
    return finish(p)


def stats(repos,commits,stamp):
    p=base('Atividade no GitHub','FIG. 02 / REGISTRO DIGITAL')
    for y,label,value,detail in [(76,'Repositórios',repos,'Todos os repositórios públicos da conta'),(192,'Commits',commits,'Seus commits nas branches padrão dos seus repositórios públicos')]:
        p.append(f'<rect x="20" y="{y}" width="440" height="104" rx="5" fill="#0D1929" stroke="{BORDER}"/>')
        p.append(text(34,y+22,label,14,MUTED))
        p.append(text(34,y+63,f'{value:,}'.replace(',','.') if value is not None else '—',36,GOLD,weight='bold',font='Georgia, serif'))
        p.append(text(34,y+87,detail,11,MUTED))
    p.append(text(240,340,stamp,10,MUTED,'middle'))
    return finish(p)


def main():
    if '--preview' in sys.argv:
        counts,total,repos,commits={},None,None,None
        stamp='Aguardando primeira atualização'
    else:
        counts,total,repos,commits=collect()
        stamp='Atualizado em '+datetime.now(timezone.utc).strftime('%d/%m/%Y')+' UTC'
        print(f'Repositórios públicos: {repos}; commits próprios: {commits}; projetos do radar: {total}',flush=True)
    names=sorted(counts, key=lambda n: (-counts[n], n.casefold()))
    outputs={'competencias.svg':radar(names,counts,total),'github-stats.svg':stats(repos,commits,stamp)}
    (ROOT/'assets').mkdir(exist_ok=True)
    for name,content in outputs.items():
        (ROOT/'assets'/name).write_text(content,encoding='utf-8')


if __name__=='__main__':
    main()
