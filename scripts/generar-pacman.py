"""Convierte únicamente los días y niveles del calendario público en un SVG."""
from datetime import date, datetime, timedelta, timezone
from argparse import ArgumentParser
from urllib.parse import urlencode
from xml.etree import ElementTree
from html.parser import HTMLParser
from math import hypot
from pathlib import Path
from urllib.request import Request, urlopen

URL = "https://github.com/users/yarbravo5/contributions"
DESTINATION = Path(__file__).resolve().parents[1] / "assets/pacman-contribuciones.svg"
MONTHS = "Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split()
STEP = 15
PALETTE = ("#302c41", "#59d4de", "#af91ff", "#ff81bb", "#ffd478")


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        if tag != "td":
            return
        cell = dict(attrs)
        if "ContributionCalendar-day" not in cell.get("class", "").split():
            return
        level = cell.get("data-level")
        if level in {"0", "1", "2", "3", "4"} and cell.get("data-date"):
            self.days[date.fromisoformat(cell["data-date"])] = int(level)


def render(days, year, today):
    start = date(year, 1, 1)
    end = min(today, date(year, 12, 31))
    if not all(start + timedelta(days=i) in days for i in range((end - start).days + 1)):
        raise ValueError("GitHub no devolvió un año completo. Se conserva el SVG anterior.")
    sunday = start - timedelta(days=(start.weekday() + 1) % 7)
    weeks = (end - sunday).days // 7 + 1
    grid = []
    for col in range(weeks):
        for row in (range(7) if col % 2 == 0 else reversed(range(7))):
            day = sunday + timedelta(days=col * 7 + row)
            if start <= day <= end:
                grid.append((day, 29 + STEP * col, 63 + STEP * row, days[day]))
    width = max(575, STEP * 51 + 58 + STEP * (weeks > 52))
    distances = [0.0]
    for (_, x1, y1, _), (_, x2, y2, _) in zip(grid, grid[1:]):
        distances.append(distances[-1] + hypot(x2-x1, y2-y1))
    speed = STEP / 0.083
    travel = distances[-1] / speed
    cycle = travel + 2.8
    duration = f'{cycle:.4f}s'
    coordinates = " ".join(f"{x} {y}" for _, x, y, _ in grid)
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="196" viewBox="0 0 {width} 196" role="img">',
        '<title>Pac-Man y mis contribuciones</title>',
        '<desc>Niveles de actividad visibles en el calendario público de GitHub durante el año indicado.</desc>',
        '<style>text{font-family:Georgia,&quot;Times New Roman&quot;,serif;font-style:italic;font-weight:600}@media(prefers-reduced-motion:reduce){.motion{display:none}}@media not all and (prefers-reduced-motion:reduce){.stationary{display:none}}</style>',
        f'<rect x=".5" y=".5" width="{width-1}" height="195" rx="15" fill="#191924" stroke="#474159"/>',
        '<text x="24" y="24" fill="#ffe093" font-size="18">Pac-Man · Mis contribuciones</text>',
        f'<text x="{width-24}" y="24" text-anchor="end" fill="#cec4de" font-size="16">{year}</text>',
        f'<path d="M24 34H{width-24}" stroke="#474159"/>']
    labels = {}
    for day, x, _, _ in sorted(grid):
        labels.setdefault((day.year, day.month), x)
    last_x = -100
    for (_, month), x in labels.items():
        if x - last_x >= 30 and x < width - 32:
            lines.append(f'<text x="{x-5}" y="49" fill="#c2bdd1" font-size="13">{MONTHS[month-1]}</text>')
            last_x = x
    squares = "".join(f"M{x-5},{y-5}h10v10h-10z" for _, x, y, _ in grid)
    lines.append(f'<path fill="{PALETTE[0]}" d="{squares}"/>')
    for i, (_, x, y, level) in enumerate(grid):
        if level == 0:
            continue
        pellet = f'<rect x="{x-5}" y="{y-5}" width="10" height="10" rx="2.5" fill="{PALETTE[level]}"'
        key = distances[i] / (speed * cycle)
        lines.extend([f'{pellet} class="stationary"/>',
            f'{pellet} class="motion"><animate attributeName="opacity" dur="{duration}" repeatCount="indefinite" calcMode="discrete" values="1;0;0" keyTimes="0;{max(.0001,key):.5f};1"/></rect>'])
    # Pausa al finalizar y reinicia sin recorrer el tablero en sentido inverso.
    if len(grid) > 1:
        lines.extend(['<g class="motion">',
        f'<animateMotion path="M {coordinates}" rotate="auto" dur="{duration}" repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;{travel/cycle:.6f};1" calcMode="linear"/>',
        '<path fill="#ffd567" d="M0 0 5.6-4.5A7 7 0 1 0 5.6 4.5Z">',
        '<animate attributeName="d" dur=".28s" repeatCount="indefinite" values="M0 0 5.6-4.5A7 7 0 1 0 5.6 4.5Z;M0 0 7-.25A7 7 0 1 0 7 .25Z;M0 0 5.6-4.5A7 7 0 1 0 5.6 4.5Z"/>',
        '</path></g>'])
    lines.extend([
        '<text x="24" y="175" fill="#cec4de" font-size="13">Según el calendario público de GitHub</text>',
        f'<text x="{width-166}" y="175" fill="#cec4de" font-size="13">Menos</text>'])
    for level, fill in enumerate(PALETTE):
        lines.append(f'<rect x="{width-118+level*13}" y="166" width="9" height="9" rx="2" fill="{fill}"/>')
    lines.extend([f'<text x="{width-45}" y="175" fill="#cec4de" font-size="13">Más</text>', '</svg>'])
    return "\n".join(lines) + "\n"


def main():
    cli = ArgumentParser()
    cli.add_argument("--historico", action="store_true", help="También regenera 2021 y años posteriores cerrados.")
    args = cli.parse_args()
    today = datetime.now(timezone.utc).date()
    years = range(2021, today.year + 1) if args.historico else (today.year,)
    for year in years:
        params = urlencode({"from": date(year, 1, 1), "to": date(year, 12, 31)})
        request = Request(f"{URL}?{params}", headers={"User-Agent": "yarbravo5-profile-calendar/1.1"})
        with urlopen(request, timeout=20) as response:
            parser = CalendarParser()
            parser.feed(response.read(1_000_000).decode())
        if not parser.days:
            raise ValueError("No se encontró el calendario público de GitHub.")
        svg = render(parser.days, year, today)
        ElementTree.fromstring(svg)
        target = DESTINATION.with_name(f"pacman-{year}.svg")
        target.write_text(svg, encoding="utf-8")
        if year == today.year:
            DESTINATION.write_text(svg, encoding="utf-8")
        print(f"Calendario {year}: {len(parser.days)} días recibidos.")


if __name__ == "__main__":
    main()
