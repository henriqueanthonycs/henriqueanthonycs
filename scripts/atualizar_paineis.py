"""Atualiza o perfil exclusivamente a partir de dados públicos do GitHub."""
import argparse
import json
import math
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, quote, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import time
import sys
from html import escape

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
USER = os.environ.get('GITHUB_REPOSITORY_OWNER', 'henriqueanthonycs')
BG, BORDER, INK, MUTED, GOLD, BLUE = '#15171B', '#3C3C3B', '#E7E3D9', '#A4A6A8', '#C3AC82', '#8EAEB9'
ICONS = {'Python':'python','JavaScript':'js','TypeScript':'ts','HTML':'html','CSS':'css','C':'c','C++':'cpp','C#':'cs','Java':'java','Go':'go','Rust':'rust','Ruby':'ruby','PHP':'php','Shell':'bash','R':'r','Lua':'lua','Swift':'swift','Kotlin':'kotlin','Dart':'dart','Scala':'scala','Julia':'julia','PowerShell':'powershell'}

def api(path, params=None):
    url = 'https://api.github.com' + path + ('?' + urlencode(params) if params else '')
    headers = {'Accept':'application/vnd.github+json','User-Agent':'public-profile-panels','X-GitHub-Api-Version':'2022-11-28'}
    # Consultas públicas: não dependem da autorização de outros repositórios.
    # O token do workflow é uma alternativa para endpoints fora da busca global.
    token = os.getenv('GITHUB_TOKEN')
    modes = [None, token] if token and not path.startswith('/search/') else [None]
    last = None
    for credential in modes:
        request_headers = dict(headers)
        if credential:
            request_headers['Authorization'] = 'Bearer ' + credential
        for attempt in range(2):
            try:
                print(f'Consultando {path} ({"autenticado" if credential else "publico"})', flush=True)
                with urlopen(Request(url, headers=request_headers), timeout=30) as response:
                    return json.load(response)
            except HTTPError as exc:
                last = RuntimeError(f'{path}: HTTP {exc.code} — {exc.read(1000).decode("utf-8", "replace")}')
                print(str(last), file=sys.stderr, flush=True)
                if exc.code in (500, 502, 503, 504) and attempt == 0:
                    time.sleep(2)
                    continue
                break
            except (URLError, TimeoutError) as exc:
                last = RuntimeError(f'{path}: {exc}')
                if attempt == 0:
                    time.sleep(2)
                    continue
                break
    raise last

def pages(path, **params):
    page = 1
    while True:
        chunk = api(path, dict(params, per_page=100, page=page))
        yield from chunk
        if len(chunk) < 100: break
        page += 1

def text(x,y,s,size=12,fill=INK,anchor='start',weight='normal',font='Arial, sans-serif'):
    return f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{escape(str(s))}</text>'

def base(title, sub):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" viewBox="0 0 480 360" role="img">',f'<title>{escape(title)}</title>',f'<rect x="1" y="1" width="478" height="358" rx="8" fill="{BG}" stroke="{BORDER}"/>',text(20,24,sub,10,GOLD,weight='bold',font='monospace'),text(20,50,title,23,INK,font='Georgia, serif'),f'<path d="M20 62H460" stroke="{BORDER}"/>']

def finish(p): return '\n'.join(p+['</svg>'])+'\n'

def radar(counts, total):
    p = base('Mapa de tecnologias', 'FIG. 01 / EVIDÊNCIA NOS REPOSITÓRIOS')
    rows = sorted(counts.items(), key=lambda kv:(-kv[1],kv[0].lower()))[:8]
    n = len(rows)
    if n >= 3:
        cx,cy,r = 240,190,95
        def point(i,f):
            a=-math.pi/2+2*math.pi*i/n
            return cx+r*f*math.cos(a),cy+r*f*math.sin(a)
        def poly(vals): return ' '.join(f'{x:.2f},{y:.2f}' for i,v in enumerate(vals) for x,y in [point(i,v)])
        for level in range(1,6):
            p.append(f'<polygon points="{poly([level/5]*n)}" fill="none" stroke="{BORDER}"/>')
        for i,(label,count) in enumerate(rows):
            x,y=point(i,1); p.append(f'<line x1="{cx}" y1="{cy}" x2="{x}" y2="{y}" stroke="{BORDER}"/>')
        p.append(f'<polygon points="{poly([v/total for _,v in rows])}" fill="{BLUE}" fill-opacity=".24" stroke="{BLUE}" stroke-width="2"/>')
        for i,(label,count) in enumerate(rows):
            x,y=point(i,count/total); p.append(f'<circle cx="{x}" cy="{y}" r="3.5" fill="{BLUE}"/>')
            x,y=point(i,1.16)
            anchor='middle' if abs(x-cx)<8 else ('start' if x>cx else 'end')
            p.append(text(x,y,label,11,INK,anchor)); p.append(text(x,y+13,f'{100*count/total:.0f}%',10,GOLD,anchor))
    elif n:
        # Um polígono com menos de três eixos seria enganoso.
        for i,(label,count) in enumerate(rows):
            y=115+i*80; p.append(text(30,y,f'{label} · {100*count/total:.0f}%',14))
            p.append(f'<rect x="30" y="{y+12}" width="420" height="14" rx="4" fill="{BORDER}"/><rect x="30" y="{y+12}" width="{420*count/total}" height="14" rx="4" fill="{BLUE}"/>')
    else:
        p.append(text(240,188,'Aguardando dados de linguagens',16,MUTED,'middle'))
    p.append(text(240,325,f'Presença em {total} projetos públicos autorais' if total is not None else 'Dados ainda não consultados',10,MUTED,'middle'))
    p.append(text(240,341,'Frequência de uso, não nível de domínio · até 8 linguagens',10,MUTED,'middle'))
    return finish(p)

def stats(values, stamp):
    p=base('Atividade no GitHub','FIG. 02 / REGISTRO DIGITAL')
    for i,(label,detail) in enumerate([('Repositórios','Públicos da conta'),('Commits','Públicos indexados'),('Estrelas','Recebidas nos repositórios'),('Seguidores','No GitHub'),('Linguagens','Detectadas nos projetos'),('Forks','Recebidos nos repositórios')]):
        x=20+(i%2)*224; y=76+(i//2)*83
        p.append(f'<rect x="{x}" y="{y}" width="216" height="75" rx="5" fill="#1B1D22" stroke="{BORDER}"/>')
        p.append(text(x+12,y+17,label,12,MUTED)); v=values[i]
        p.append(text(x+12,y+47,f'{v:,}'.replace(',','.') if isinstance(v,int) else '—',27,GOLD,weight='bold',font='Georgia, serif'))
        p.append(text(x+12,y+64,detail,10,MUTED))
    if any(v is None for v in values) and not stamp.startswith('Aguardando'):
        stamp += ' · — indisponível'
    p.append(text(240,343,stamp,10,MUTED,'middle'))
    return finish(p)

def safe_url(url):
    if not url: return None
    if '://' not in url: url='https://'+url
    try:
        s=urlsplit(url)
        return url if s.scheme in ('http','https') and s.hostname and not s.username and not s.password else None
    except ValueError: return None

def link(url,label): return f'<a href="{escape(url,quote=True)}">{escape(label)}</a>'

def icon(url,label):
    return f'<a href="{escape(url,quote=True)}"><img src="https://skillicons.dev/icons?i={label}" width="44" alt="{label}"></a>'

def readme(user, repos, counts, socials, pending=False):
    name=escape(user.get('name') or user.get('login') or USER)
    bio=escape(user.get('bio') or ('Dados aguardando a primeira atualização.' if pending else ''))
    profile=user.get('html_url') or f'https://github.com/{USER}'
    parts=[f'<h1 align="center">Hello, I\'m {name}</h1>', '<h3 align="center">Analista de Dados em formação</h3>', '<p align="center"><i>Os dados revelam padrões; a curiosidade nos leva a compreender o porquê.</i></p>', '<p align="center"><img src="assets/divisor.svg" width="80%" alt="Divisor científico"></p>']
    if bio: parts += ['## Sobre mim',f'<p>{bio}</p>']
    parts += ['<h2 align="center">Conecte-se comigo</h2>', '<p align="center">'+icon(profile,'github')+'</p>']
    links=[]
    for item in socials:
        u=safe_url(item.get('url'))
        if u: links.append(link(u,item.get('provider') or urlsplit(u).hostname))
    blog=safe_url(user.get('blog'))
    if blog: links.append(link(blog,'Site pessoal'))
    if user.get('email'): links.append(link('mailto:'+user['email'],'E-mail público'))
    if links: parts.append('<p align="center">'+' · '.join(dict.fromkeys(links))+'</p>')
    parts += ['<h2 align="center">Tecnologias e ferramentas</h2>']
    langs=sorted(counts,key=lambda x:(-counts[x],x.lower()))
    if langs:
        badges=[]
        for lang in langs:
            if lang in ICONS:
                badges.append(f'<img src="https://skillicons.dev/icons?i={ICONS[lang]}" width="44" alt="{escape(lang,quote=True)}" title="{escape(lang,quote=True)}">')
            else:
                # Badge genérico para linguagens sem ícone próprio.
                badge=quote(lang.replace('-','--').replace('_','__'),safe='')
                badges.append(f'<img src="https://img.shields.io/badge/{badge}-30363D?style=for-the-badge" height="28" alt="{escape(lang,quote=True)}">')
        parts += ['<p align="center">'+'\n'.join(badges)+'</p>','<p align="center"><sub>'+escape(' · '.join(langs))+'</sub></p>']
    else: parts.append('<p align="center">Aguardando dados de linguagens.</p>' if pending else '<p align="center">Nenhuma linguagem detectada.</p>')
    topics=sorted({t for r in repos for t in r.get('topics',[])})
    if topics: parts.append('<p align="center"><sub>Tópicos dos projetos: '+escape(' · '.join(topics))+'</sub></p>')
    parts += ['<h2 align="center">Competências e atividade</h2>', '<p align="center">\n  <img src="assets/competencias.svg" width="48%" alt="Frequência de linguagens nos projetos">\n  <img src="assets/github-stats.svg" width="48%" alt="Estatísticas públicas do GitHub">\n</p>', '<p align="center"><sub>Dados públicos do GitHub · radar por frequência de uso, não proficiência · atualização diária</sub></p>', '<h2 align="center">Projetos em destaque</h2>']
    projects=sorted(repos,key=lambda r:(r.get('stargazers_count',0),r.get('pushed_at') or ''),reverse=True)[:6]
    if projects:
        parts.append('<table>\n<tr><th>Projeto</th><th>Descrição</th><th>Linguagem principal</th></tr>\n'+'\n'.join(f'<tr><td>{link(r["html_url"],r["name"])}</td><td>{escape(r.get("description") or "—")}</td><td>{escape(r.get("language") or "—")}</td></tr>' for r in projects)+'\n</table>')
    else: parts.append('Aguardando dados dos projetos.' if pending else 'Nenhum projeto público autoral disponível.')
    parts += ['<p align="center"><img src="assets/divisor.svg" width="80%" alt="Divisor científico"></p>','<p align="center"><sub>Ciência · Matemática · Computação</sub></p>']
    return '\n\n'.join(parts)+'\n'

def collect():
    u=quote(USER,safe='')
    user=api('/users/'+u)
    all_repos=[r for r in pages('/users/'+u+'/repos', type='owner') if not r.get('private')]
    projects=[r for r in all_repos if not r.get('fork') and r['name'].lower()!=USER.lower()]
    counts=Counter(); total=0
    for r in projects:
        langs=api('/repos/'+u+'/'+quote(r['name'],safe='')+'/languages')
        if langs:
            counts.update(k for k,v in langs.items() if v>0)
            total+=1
    commits = None
    try:
        result=api('/search/commits',{'q':'author:'+USER,'per_page':1})
        if result.get('incomplete_results'):
            raise RuntimeError('Busca de commits incompleta.')
        commits=result['total_count']
    except (RuntimeError, KeyError, ValueError) as exc:
        print(f'::warning::Contagem de commits indisponível: {exc}', flush=True)
    try:
        socials=list(pages('/users/'+u+'/social_accounts'))
    except (RuntimeError, ValueError) as exc:
        print(f'::warning::Links sociais indisponíveis: {exc}', flush=True)
        socials=[]
    values=[user['public_repos'],commits,sum(r['stargazers_count'] for r in all_repos),user['followers'],len(counts),sum(r['forks_count'] for r in all_repos)]
    return user, projects, counts, total, values, socials

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--preview',action='store_true'); args=parser.parse_args()
    if args.preview:
        user={'name':'Henrique Anthony','login':USER}; projects=[]; counts={}; total=None; values=[None]*6; socials=[]; stamp='Aguardando primeira atualização'
    else:
        user,projects,counts,total,values,socials=collect(); stamp='Atualizado em '+datetime.now(timezone.utc).strftime('%d/%m/%Y')+' UTC'
    # Calcula tudo antes de substituir qualquer arquivo.
    outputs={ROOT/'README.md':readme(user,projects,counts,socials,args.preview),ASSETS/'competencias.svg':radar(counts,total),ASSETS/'github-stats.svg':stats(values,stamp)}
    ASSETS.mkdir(exist_ok=True)
    for path, content in outputs.items(): path.write_text(content,encoding='utf-8')

if __name__=='__main__': main()
