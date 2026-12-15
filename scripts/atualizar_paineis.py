"""Atualiza apenas os dois SVGs. README é lido, nunca alterado."""
import json
import math
import os
import re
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
BG, BORDER, INK, MUTED, GOLD, BLUE = '#15171B','#3C3C3B','#E7E3D9','#A4A6A8','#C3AC82','#8EAEB9'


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


def selected_languages():
    readme=(ROOT/'README.md').read_text(encoding='utf-8')
    match=re.search(r'<!--\s*radar-linguagens:\s*([^\n]*?)\s*-->',readme)
    if not match:
        raise ValueError('Inclua no README o comentário <!-- radar-linguagens: Python, SQL, JavaScript, HTML, CSS -->')
    names=list(dict.fromkeys(s.strip() for s in match[1].split(',') if s.strip()))
    if not 3<=len(names)<=8 or len({s.casefold() for s in names})!=len(names):
        raise ValueError('Escolha de 3 a 8 linguagens diferentes para o radar.')
    return names


def collect(names):
    u=quote(USER,safe='')
    profile=api('/users/'+u)
    repos=[r for r in pages('/users/'+u+'/repos',type='owner') if not r.get('private')]
    projects=[r for r in repos if not r.get('fork') and r['name'].casefold()!=USER.casefold()]
    counts=Counter()
    for r in projects:
        path='/repos/'+u+'/'+quote(r['name'],safe='')
        langs=api(path+'/languages')
        detected={k.casefold() for k,v in langs.items() if v>0}
        counts.update(n for n in names if n.casefold() in detected)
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
        p.append(f'<rect x="20" y="{y}" width="440" height="104" rx="5" fill="#1B1D22" stroke="{BORDER}"/>')
        p.append(text(34,y+22,label,14,MUTED))
        p.append(text(34,y+63,f'{value:,}'.replace(',','.') if value is not None else '—',36,GOLD,weight='bold',font='Georgia, serif'))
        p.append(text(34,y+87,detail,11,MUTED))
    p.append(text(240,340,stamp,10,MUTED,'middle'))
    return finish(p)


def main():
    names=selected_languages()
    if '--preview' in sys.argv:
        counts,total,repos,commits={},None,None,None
        stamp='Aguardando primeira atualização'
    else:
        counts,total,repos,commits=collect(names)
        stamp='Atualizado em '+datetime.now(timezone.utc).strftime('%d/%m/%Y')+' UTC'
        print(f'Repositórios públicos: {repos}; commits próprios: {commits}; projetos do radar: {total}',flush=True)
    outputs={'competencias.svg':radar(names,counts,total),'github-stats.svg':stats(repos,commits,stamp)}
    (ROOT/'assets').mkdir(exist_ok=True)
    for name,content in outputs.items():
        (ROOT/'assets'/name).write_text(content,encoding='utf-8')


if __name__=='__main__':
    main()
