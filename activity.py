"""Render public GitHub activity without external image services."""
import json
import sys
from collections import Counter
from datetime import date
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.counts = {}
        self.current = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'td' and 'data-date' in a and 'data-level' in a:
            self.days[date.fromisoformat(a['data-date'])] = (a['id'], int(a['data-level']))
        if tag == 'tool-tip':
            self.current = a.get('for')

    def handle_data(self, data):
        if self.current and 'contribution' in data:
            first = data.split()[0]
            self.counts[self.current] = 0 if first == 'No' else int(first.replace(',', ''))

    def handle_endtag(self, tag):
        if tag == 'tool-tip':
            self.current = None


def fetch(url):
    req = Request(url, headers={'Accept-Language': 'en-US', 'User-Agent': 'Zyared-profile'})
    with urlopen(req, timeout=30) as response:
        return response.read().decode()


def render(repos, html):
    cal = Calendar()
    cal.feed(html)
    dates = sorted(cal.days)
    if not 350 <= len(dates) <= 371 or not repos:
        raise ValueError('Missing GitHub data')
    counts = [cal.counts[cal.days[d][0]] for d in dates]
    streak = best = 0
    for n in counts:
        streak = streak + 1 if n else 0
        best = max(best, streak)
    languages = Counter(r['language'] for r in repos if r['language'])
    print(dates[0], dates[-1], len(repos), sum(counts), best, languages)
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="356" viewBox="0 0 1200 356">
<style>text{font-family:Consolas,monospace;font-weight:bold}
</style>
<rect width="1200" height="356" fill="#080609"/>''']
    for x, name, val in [(30, 'PUBLIC REPOS', len(repos)),
                         (323, 'STARS', sum(r['stargazers_count'] for r in repos)),
                         (610, 'CONTRIBUTIONS', sum(counts)),
                         (926, 'BEST STREAK', str(best) + ' d')]:
        svg.append(f'<text x="{x}" y="41" font-size="18" letter-spacing="2" fill="#ff3456">{name}</text>'
                   f'<text x="{x}" y="91" font-size="43" fill="#fff1ee">{val}</text>')
    route = []
    for d, n in zip(dates, counts):
        col = ((d - dates[0]).days + (dates[0].weekday()+1)%7)//7
        x, y = 32 + col*21.5, 115 + (d.weekday()+1)%7*21
        color = ['#26161d', '#73142b', '#b30b2f', '#ff153c', '#ff8090'][cal.days[d][1]]
        svg.append(f'<rect x="{x}" y="{y}" width="17" height="17" rx="3" fill="{color}"/>')
        if n:
            if route:
                px, py = route[-1]
                while px != x or py != y:
                    if px != x:
                        px += 21.5
                    elif py != y:
                        py += 21 if py < y else -21
                    route.append((px, py))
            else:
                route.append((x, y))
            svg.append(f'<rect x="{x}" y="{y}" width="17" height="17" rx="3" '
                       f'class="food" style="animation-delay:{len(route)*0.17:.2f}s" fill="#ffefeb" opacity="0"/>')
    if len(route) > 1:
        total = (len(route) + 10) * 0.17
        frames = ''.join(f'{100*i/(len(route)+10):.4f}%{{transform:translate({x}px,{y}px)}}'
                         for i, (x, y) in enumerate(route + [(-40, -40)]))
        svg.append('<style>@media(prefers-reduced-motion:no-preference){'
                   f'.snake{{animation:move {total}s steps(1) infinite}}'
                   f'.food{{animation:eat {total}s linear infinite}}'
                   '@keyframes eat{0%{opacity:1}9%,100%{opacity:0}}'
                   '@keyframes move{' + frames + '}}</style>')
        for i in reversed(range(7)):
            color = "#ff3456" if i else "#fff1ee"
            svg.append(f'<rect x="{i/2}" y="{i/2}" width="{17-i}" height="{17-i}" rx="4" '
                       f'class="snake" style="animation-delay:{i*0.17:.2f}s;transform:translateX(-50px)" '
                       f'fill="{color}" opacity="{1-i/9:.2f}"/>')
    svg.append(f'<text x="32" y="287" font-size="17" fill="#d8a6b2">{dates[0]}  —  {dates[-1]}</text>')
    line = '    /    '.join(f'{lang} ×{n}' for lang, n in languages.most_common(6))
    svg.append(f'<text x="32" y="332" font-size="20" fill="#fff1ee">{escape(line)}</text></svg>')
    Path('assets/activity.svg').write_text('\n'.join(svg), encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) == 3:
        render(json.loads(Path(sys.argv[1]).read_bytes()), Path(sys.argv[2]).read_text(encoding='utf8'))
    else:
        public = []
        for page in range(1, 101):
            batch = json.loads(fetch(f'https://api.github.com/users/Zyared/repos?per_page=100&page={page}'))
            public.extend(batch)
            if len(batch) < 100:
                break
        render(public, fetch('https://github.com/users/Zyared/contributions'))
