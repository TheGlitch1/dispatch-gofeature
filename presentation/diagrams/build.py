#!/usr/bin/env python3
"""Génère les schémas SVG des slides (presentation/diagrams/*.svg).

Usage : python3 presentation/diagrams/build.py
Palette alignée sur le thème Marp orange-dark. Fond transparent.
"""

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent

ORANGE = '#ff7900'
ORANGE_SOFT = '#2a1a0c'
SURFACE = '#161616'
BORDER = '#3a3a3a'
TEXT = '#f2f2f2'
MUTED = '#a3a3a3'
FAINT = '#6e6e6e'
KO = '#e5534b'
OK = '#4caf7d'
FONT = "Inter, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
MONO = "'JetBrains Mono', 'Cascadia Code', Consolas, monospace"


class Svg:
    def __init__(self, width, height):
        self.w, self.h, self.parts = width, height, []

    def node(self, x, y, w, h, lines, sub=None, kind='default', mono=False):
        stroke, fill, color, dash = BORDER, SURFACE, TEXT, ''
        if kind == 'accent':
            stroke, fill = ORANGE, ORANGE_SOFT
        elif kind == 'ko':
            stroke, color = KO, KO
        elif kind == 'ok':
            stroke = OK
        elif kind == 'off':
            stroke, color, dash = FAINT, MUTED, ' stroke-dasharray="6 5"'
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="2"{dash}/>'
        )
        lines = [lines] if isinstance(lines, str) else lines
        total = len(lines) * 26 + (22 if sub else 0)
        ty = y + h / 2 - total / 2 + 19
        family = MONO if mono else FONT
        size = 16 if mono else 20
        for line in lines:
            self.parts.append(
                f'<text x="{x + w / 2}" y="{ty}" text-anchor="middle" font-family="{family}" '
                f'font-size="{size}" font-weight="600" fill="{color}">{escape(line)}</text>'
            )
            ty += 26
        if sub:
            self.parts.append(
                f'<text x="{x + w / 2}" y="{ty + 2}" text-anchor="middle" font-family="{FONT}" '
                f'font-size="15" fill="{MUTED}">{escape(sub)}</text>'
            )

    def arrow(self, x1, y1, x2, y2, label=None, kind='default', label_dy=-10):
        color = {'accent': ORANGE, 'ko': KO}.get(kind, FAINT)
        self.parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2.5" '
            f'marker-end="url(#head-{kind})"/>'
        )
        if label:
            self.parts.append(
                f'<text x="{(x1 + x2) / 2}" y="{(y1 + y2) / 2 + label_dy}" text-anchor="middle" '
                f'font-family="{FONT}" font-size="15" fill="{MUTED}">{escape(label)}</text>'
            )

    def path_arrow(self, d, kind='default'):
        color = {'accent': ORANGE, 'ko': KO}.get(kind, FAINT)
        self.parts.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.5" marker-end="url(#head-{kind})"/>'
        )

    def label(self, x, y, text, size=15, color=MUTED, anchor='start', weight='600', upper=True):
        text = text.upper() if upper else text
        spacing = ' letter-spacing="1.5"' if upper else ''
        self.parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}"{spacing}>{escape(text)}</text>'
        )

    def save(self, name):
        markers = ''.join(
            f'<marker id="head-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
            for k, c in (('default', FAINT), ('accent', ORANGE), ('ko', KO))
        )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}"><defs>{markers}</defs>{"".join(self.parts)}</svg>\n'
        )
        (OUT / f'{name}.svg').write_text(svg, encoding='utf-8')


def row(svg, y, h, items, gap=48, x0=0, width=None, labels=None, kinds=None):
    """Draw a horizontal row of nodes linked by arrows. items: (lines, sub, kind, mono)."""
    width = width or svg.w
    n = len(items)
    w = (width - gap * (n - 1)) / n
    xs = [x0 + i * (w + gap) for i in range(n)]
    for i, (lines, sub, kind, mono) in enumerate(items):
        svg.node(xs[i], y, w, h, lines, sub, kind, mono)
        if i:
            lab = labels[i - 1] if labels else None
            k = kinds[i - 1] if kinds else 'default'
            svg.arrow(xs[i] - gap + 4, y + h / 2, xs[i] - 4, y + h / 2, lab, k)
    return xs, w


def bug_cycle():
    s = Svg(1100, 130)
    row(s, 10, 110, [
        (['Fonctionnalité', 'prête'], 'testée, relue', 'default', False),
        (['Livrée en', 'production'], None, 'default', False),
        (['Un bug', 'apparaît'], 'côté utilisateurs', 'ko', False),
        (['Correctif,', 'revue, CI,', 'déploiement'], 'des heures', 'default', False),
        (['Retour à', 'la normale'], None, 'off', False),
    ], gap=40, kinds=['default', 'default', 'ko', 'default'])
    s.save('01-bug-cycle')


def switch():
    s = Svg(1000, 260)
    s.node(0, 85, 260, 90, 'smart_dispatch', 'le flag', 'accent', mono=True)
    s.path_arrow('M260,130 C330,130 330,55 420,55', 'accent')
    s.path_arrow('M260,130 C330,130 330,205 420,205')
    s.label(345, 70, 'true', color=ORANGE, upper=False)
    s.label(345, 205, 'false', upper=False)
    s.node(430, 15, 570, 80, 'Nouveau comportement', 'criticité, puis échéance', 'accent')
    s.node(430, 165, 570, 80, 'Ancien comportement', "ordre d'arrivée")
    s.save('02-switch')


def deploy_release():
    s = Svg(1100, 280)
    s.label(0, 22, 'Sans flag — les deux en même temps')
    s.node(0, 38, 1100, 70, 'Déployer = Activer', "pour tout le monde, d'un coup")
    s.label(0, 160, 'Avec flag — on choisit quand et pour qui')
    row(s, 176, 90, [
        ('Déployer', 'code éteint', 'off', False),
        ('Activer la QA', None, 'default', False),
        (['Activer une', 'équipe pilote'], None, 'default', False),
        ('Activer pour tous', None, 'accent', False),
    ], gap=44, kinds=['default', 'default', 'accent'])
    s.save('03-deploy-release')


def architecture():
    s = Svg(1100, 120)
    row(s, 10, 100, [
        ('Navigateur', None, 'default', False),
        ('web', 'nginx + Vue', 'default', False),
        ('api', 'Symfony — lit le flag', 'accent', False),
        ('flags', 'GOFF — étape 3', 'off', False),
    ], gap=70, labels=[':8088', '/api', 'HTTP'])
    s.save('04-architecture')


def stairs():
    s = Svg(1100, 380)
    w, gap = 340, 40
    steps = [
        (220, 'Étape 1', 'Legacy', 'Flag compilé avec l’app', 'Limite : basculer = redéployer', 'default'),
        (290, 'Étape 2', 'Legacy ++', 'Fichier relu à chaud', 'Limite : pour tout le monde', 'default'),
        (370, 'Étape 3', 'OpenFeature + GOFF', 'Moteur de décision dédié', 'Ciblage, 1 s, repli visible', 'accent'),
    ]
    for i, (h, step, title, line1, line2, kind) in enumerate(steps):
        x, y = i * (w + gap), 380 - h
        fill = ORANGE_SOFT if kind == 'accent' else SURFACE
        top = ORANGE if kind == 'accent' else FAINT
        s.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{BORDER}" stroke-width="2"/>')
        s.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="5" fill="{top}"/>')
        s.label(x + 24, y + 40, step, color=ORANGE)
        s.label(x + 24, y + 76, title, size=26, color=TEXT, weight='700', upper=False)
        s.label(x + 24, y + 112, line1, size=18, color=MUTED, weight='400', upper=False)
        s.label(x + 24, y + 140, line2, size=18, color=MUTED, weight='400', upper=False)
    s.save('05-stairs')


def legacy_chain():
    s = Svg(1100, 120)
    row(s, 10, 100, [
        ('feature_flags.yaml', 'config/packages', 'default', True),
        (['%feature.', 'smart_dispatch%'], 'paramètre compilé', 'default', True),
        ('FlagDecision', 'constructeur', 'accent', True),
        ('QueueProvider', 'choisit le tri', 'default', True),
        ('JSON → Vue', 'decision = config', 'default', False),
    ], gap=24)
    s.save('06-legacy-chain')


def legacy_plus():
    s = Svg(1100, 120)
    row(s, 10, 100, [
        ('flags/features.yaml', 'sur la machine', 'default', True),
        ('Conteneur api', '/app/demo-flags', 'default', False),
        ('FlagDecision', 'Yaml::parseFile()', 'accent', True),
    ], gap=190, labels=['volume monté', 'relu à chaque requête'], kinds=['default', 'accent'])
    s.save('07-legacy-plus')


def openfeature():
    s = Svg(1100, 120)
    row(s, 10, 100, [
        ('FlagDecision', "code de l'app", 'default', True),
        ('SDK OpenFeature', 'API standard', 'accent', False),
        ('Provider GOFF', 'adaptateur', 'default', False),
        ('Relay proxy', 'conteneur flags', 'default', False),
        ('flags.goff.yaml', 'les règles', 'default', True),
    ], gap=40, labels=[None, None, 'HTTP', '1 s'])
    s.save('08-openfeature')


def targeting():
    s = Svg(560, 250)
    s.label(0, 18, 'Contexte')
    s.label(370, 18, 'Variation')
    s.node(0, 34, 220, 80, 'dispatch-qa', 'targetingKey', 'accent', mono=True)
    s.arrow(224, 74, 366, 74, 'règle ciblée', 'accent')
    s.node(370, 34, 190, 80, 'priority', 'true', 'accent', mono=True)
    s.node(0, 160, 220, 80, 'dispatch-standard', 'targetingKey', mono=True)
    s.arrow(224, 200, 366, 200, 'defaultRule')
    s.node(370, 160, 190, 80, 'arrival', 'false', mono=True)
    s.save('09-targeting')


def fallback():
    s = Svg(1100, 250)
    s.node(0, 75, 230, 100, 'FlagDecision', 'demande la valeur', mono=True)
    s.path_arrow('M230,125 C300,125 300,50 380,50', 'ko')
    s.label(305, 40, 'timeout 1,5 s', upper=False)
    s.node(390, 10, 300, 80, 'Moteur indisponible', 'docker compose stop flags', 'ko')
    s.path_arrow('M230,125 C300,125 300,200 380,200', 'accent')
    s.label(305, 225, 'repli', upper=False)
    s.node(390, 160, 300, 80, 'Valeur par défaut', 'false', 'default')
    s.arrow(694, 200, 796, 200, None, 'accent')
    s.node(800, 160, 300, 80, 'decision: fallback', "l'app continue", 'accent', mono=True)
    s.save('10-fallback')


if __name__ == '__main__':
    for build in (bug_cycle, switch, deploy_release, architecture, stairs, legacy_chain,
                  legacy_plus, openfeature, targeting, fallback):
        build()
    print('SVG générés dans', OUT)
