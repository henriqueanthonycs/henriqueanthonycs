"""Atualiza apenas os dois SVGs. README nunca é lido nem alterado."""
# Versao 2026-12-15: paineis sem legendas, indentacao validada.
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

