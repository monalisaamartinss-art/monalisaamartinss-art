"""Atualiza cartões e animação usando dados públicos reais do proprietário."""

import datetime as dt
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import urllib.request

USER = os.environ.get('GITHUB_USER', 'monalisaamartinss-art')
if not re.fullmatch(r'[A-Za-z0-9-]+', USER):
    raise ValueError('Nome de usuário GitHub inválido')
ASSETS = Path(__file__).resolve().parents[1] / 'assets'
STAMP = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d')


def fetch(url):
    headers = {'User-Agent': 'github-profile-public-data'}
    token = os.environ.get('GITHUB_TOKEN')
    if token and url.startswith('https://api.github.com/'):
        headers['Authorization'] = f'Bearer {token}'
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read().decode('utf-8')


def api(path):
    return json.loads(fetch('https://api.github.com' + path))


def document(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img"><title>{escape(title)}</title>'
            f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="16" '
            f'fill="#0d1117" stroke="#30363d"/>{body}</svg>')


def text(x, y, value, size=14, color='#cbd5e1', extra=''):
    return (f'<text x="{x}" y="{y}" font-family="Segoe UI,Arial,sans-serif" '
            f'font-size="{size}" fill="{color}" {extra}>{escape(str(value))}</text>')


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if 'data-date' in values and 'data-level' in values:
            self.days[values['data-date']] = int(values['data-level'])


def build_snake(calendar):
    today = dt.date.fromisoformat(STAMP)
    start = today - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    colors = ['#1b2438', '#24465f', '#23788d', '#21afc7', '#7deaf4']
    grid = []
    route = []
    active = 0
    for column in range(53):
        rows = range(7) if column % 2 == 0 else range(6, -1, -1)
        for row in rows:
            day = start + dt.timedelta(days=column * 7 + row)
            level = calendar.days.get(day.isoformat(), 0) if day <= today else 0
            active += int(level > 0)
            x, y = 38 + column * 16, 84 + row * 16
            grid.append(f'<rect x="{x}" y="{y}" width="11" height="11" rx="3" '
                        f'fill="{colors[min(level, 4)]}"><title>{day}: nível {level}</title></rect>')
            route.append((x, y))
    # Volta pela margem para manter o movimento contínuo no fechamento do loop.
    route += [(886, 196), (38, 196), route[0]]
    duration = 36
    keys = ''.join(f'{i/(len(route)-1)*100:.4f}%{{transform:translate({x}px,{y}px)}}'
                   for i, (x, y) in enumerate(route))
    css = (f'<style>@keyframes route{{{keys}}}'
           f'.part{{animation:route {duration}s linear infinite}}'
           '@media(prefers-reduced-motion:reduce){.part{animation:none}}</style>')
    parts = []
    for index in range(7, -1, -1):
        color = '#a78bfa' if index > 3 else '#22d3ee'
        shape = (f'<rect width="11" height="11" rx="4" fill="{color}"/>')
        if index == 0:
            shape += '<circle cx="4" cy="4" r="1" fill="#0d1117"/><circle cx="8" cy="4" r="1" fill="#0d1117"/>'
        delay = -duration + index * duration / (len(route)-1)
        parts.append(f'<g class="part" style="animation-delay:{delay:.5f}s" '
                     f'transform="translate(38 84)">{shape}</g>')
    body = (css + text(36, 38, 'CONTRIBUTION QUEST', 20, '#f1f5f9', 'font-weight="700"')
            + text(36, 59, USER, 11, '#67e8f9') + ''.join(grid) + ''.join(parts)
            + text(36, 241, f'{active} dias ativos no calendário público · {STAMP}', 11)
            + text(696, 241, 'BUILD. PLAY. REPEAT.', 11, '#a78bfa'))
    return document(928, 264, f'Contribuições públicas de {USER}', body)


def main():
    profile = api(f'/users/{USER}')
    repos = []
    page = 1
    while True:
        batch = api(f'/users/{USER}/repos?per_page=100&page={page}')
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    languages = {}
    for repo in repos:
        if repo['fork']:
            continue
        for language, count in api(f'/repos/{USER}/{repo["name"]}/languages').items():
            languages[language] = languages.get(language, 0) + count
    calendar = Calendar()
    year = dt.date.fromisoformat(STAMP).year
    for calendar_year in (year - 1, year):
        calendar.feed(fetch(f'https://github.com/users/{USER}/contributions'
                            f'?from={calendar_year}-01-01&to={calendar_year}-12-31'))
    if not calendar.days:
        raise RuntimeError('Calendário público não reconhecido; arquivos anteriores preservados')
    body = text(24, 35, 'GitHub público', 16, '#c4b5fd', 'font-weight="600"')
    values = [(25, 80, len(repos), 'Repositórios'),
              (260, 80, sum(r['stargazers_count'] for r in repos), 'Estrelas'),
              (25, 142, sum(r['forks_count'] for r in repos), 'Forks'),
              (260, 142, profile['followers'], 'Seguidores')]
    for x, y, value, label in values:
        body += text(x, y, value, 28, '#67e8f9', 'font-weight="700"') + text(x, y+20, label, 12)
    body += text(24, 195, f'Dados públicos · {STAMP}', 10, '#94a3b8')
    stats = document(490, 218, 'Estatísticas públicas do GitHub', body)
    body = text(24, 35, 'Linguagens no código público', 16, '#c4b5fd')
    total = sum(languages.values())
    if not total:
        body += text(24, 87, 'Ainda sem código público para analisar.', 12)
    for index, (language, count) in enumerate(sorted(languages.items(), key=lambda item: -item[1])[:5]):
        y = 66 + 24*index
        percent = 100*count/total
        body += text(24, y, language, 12)
        body += f'<rect x="155" y="{y-9}" width="{120*percent/100:.2f}" height="6" rx="3" fill="#a78bfa"/>'
        body += text(288, y, f'{percent:.1f}%', 10)
    body += text(24, 195, f'Dados públicos · {STAMP}', 10, '#94a3b8')
    outputs = {'stats.svg': stats,
               'languages.svg': document(368, 218, 'Linguagens dos repositórios públicos próprios', body),
               'contribution-quest.svg': build_snake(calendar)}
    ASSETS.mkdir(parents=True, exist_ok=True)
    for name, content in outputs.items():
        (ASSETS/name).write_text(content, encoding='utf-8')
    print(f'Atualizados {len(outputs)} arquivos para {USER}; {len(repos)} repositórios públicos.')


if __name__ == '__main__':
    main()
