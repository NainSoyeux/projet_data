"""Construit les PDF du rendu à partir des textes versionnés."""
from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
SLIDES = ROOT / 'slides'


def clean(text: str) -> str:
    text = re.sub(r'\[([^]]+)\]\([^)]*\)', r'\1', text)
    return text.replace('**', '').replace('`', '').replace('*', '')


def document(content: str, target: str, size: float = 11, footer: str = 'Mathis Lucas et Romain Lafont') -> None:
    paragraphs = [line.strip() for line in content.splitlines() if line.strip() and line.strip() != '---']
    with PdfPages(DOCS / target) as pdf:
        fig = renderer = None
        y = 0.0
        page = 0

        def new_page():
            nonlocal fig, renderer, y, page
            if fig is not None:
                pdf.savefig(fig)
                plt.close(fig)
            page += 1
            fig = plt.figure(figsize=(8.27, 11.69), dpi=110, facecolor='white')
            fig.text(.09, .952, 'PROJET DATA  /  ANTICIPER LA DÉFAILLANCE', fontsize=7.5,
                     weight='bold', color='#4f7777')
            fig.add_artist(Line2D([.09, .91], [.935, .935], transform=fig.transFigure,
                                  color='#d7e3e1', lw=.8))
            fig.text(.09, .052, footer, fontsize=7.5, color='#65767a')
            fig.text(.91, .052, f'{page}', fontsize=8, ha='right', color='#65767a')
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            y = .895

        def wrap(text: str, font: FontProperties, width: float) -> list[str]:
            words = text.split()
            lines, current = [], ''
            for word in words:
                trial = f'{current} {word}'.strip()
                pixels = renderer.get_text_width_height_descent(trial, font, ismath=False)[0]
                if current and pixels > width:
                    lines.append(current)
                    current = word
                else:
                    current = trial
            return lines + ([current] if current else [])

        new_page()
        for raw in paragraphs:
            level = len(raw) - len(raw.lstrip('#')) if raw.startswith('#') else 0
            bullet = raw.startswith('- ') or bool(re.match(r'^\d+\. ', raw))
            label = clean(raw.lstrip('#').strip())
            if bullet and raw.startswith('- '):
                label = '•  ' + clean(raw[2:])
            fs = 20 if level == 1 else 13 if level == 2 else 11.5 if level else size
            bold = bool(level)
            font = FontProperties(family='DejaVu Sans', size=fs, weight='bold' if bold else 'normal')
            left = .11 if bullet else .09
            lines = wrap(label, font, fig.bbox.width * (.91-left))
            line_height = fs * (1.38 if level else 1.43) / (fig.get_figheight() * 72)
            before = .020 if level == 1 else .018 if level else .006
            after = .012 if level else .010
            needed = before + len(lines)*line_height + after
            if y - needed < (.24 if level else .095):
                new_page()
            y -= before
            for line in lines:
                fig.text(left, y, line, fontsize=fs, weight='bold' if bold else 'normal',
                         color='#173d43' if bold else '#26343a', va='top')
                y -= line_height
            y -= after
        pdf.savefig(fig)
        plt.close(fig)


def slide(pdf, title, body, number, chart=None, highlight=None, source='Projet Data'):
    fig, ax = plt.subplots(figsize=(12.8, 7.2))
    fig.patch.set_facecolor('#f7f8f6')
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis('off')
    ax.text(.06, .87, title, fontsize=25, weight='bold', color='#163e42', va='top')
    ax.plot([.06, .94], [.79, .79], color='#85aca7', lw=2)
    y=.69
    for item in body:
        for line in textwrap.wrap(item, width=78, break_long_words=False):
            ax.text(.08, y, line, fontsize=17, color='#20303a', va='top')
            y -= .065
        y -= .045
    if highlight:
        value, explanation = highlight
        ax.text(.08, .27, value, fontsize=46, weight='bold', color='#176d69', va='center')
        ax.text(.08, .18, explanation, fontsize=15, color='#446063', va='center')
    if chart is not None:
        inset=fig.add_axes([.16,.25,.68,.33]); inset.set_facecolor('#f7f8f6')
        sectors=['Construction','Commerce','Restauration']
        vals=[chart[s] for s in ('43','47','56')]
        inset.barh(sectors,vals,color='#167d77')
        inset.set_xlim(0,60); inset.set_xlabel('Rappel attendu à 10 % (%)')
        for i,v in enumerate(vals): inset.text(v+.7,i,f'{v:.1f} %',va='center')
        inset.invert_yaxis()
    ax.text(.06,.055,source,fontsize=9,color='#62717b')
    ax.text(.94,.055,str(number),fontsize=9,color='#62717b',ha='right')
    pdf.savefig(fig); plt.close(fig)


def slides():
    SLIDES.mkdir(exist_ok=True)
    results=json.loads((DOCS/'resultats-rendu.json').read_text())
    with PdfPages(SLIDES/'soutenance.pdf') as pdf:
        slide(pdf,'Quels dossiers examiner en priorité ?',[
            'Mathis Lucas et Romain Lafont',
            'Une étude des comptes annuels et des premières procédures judiciaires.'],1,
            highlight=('2020–2025','Construction, commerce et restauration'))
        slide(pdf,'Nous cherchons à orienter une revue humaine',[
            'Nous classons les dossiers selon la première procédure observée en année N.',
            'Nous comparons les modèles avec la même capacité d’examen.'],2,
            highlight=('10 %','des dossiers examinés par secteur'),source='Source : cahier des charges')
        slide(pdf,'Un dossier, trois exercices de comptes',[
            'Nous relions les comptes INPI, l’historique Sirene et les annonces BODACC.',
            'Le découpage train, validation et test se fait par entreprise.'],3,
            highlight=('3 secteurs','43 · Construction    47 · Commerce    56 · Restauration'),source='Source : notebook, sections 1 et 2')
        slide(pdf,'Nous avons comparé trois approches',[
            'Le CART donne des règles courtes ; la logistique et XGBoost captent d’autres relations.',
            'Nous choisissons les réglages sur validation et gardons le test pour comparer.'],4,
            highlight=('3 modèles','CART    ·    Régression logistique    ·    XGBoost'),source='Source : notebook, sections 3 à 5')
        slide(pdf,'Le test conduit à des choix prudents',[
            'À 10 % de dossiers examinés, nous retenons la logistique en 43 et le CART en 47 et 56.'],5,
            chart={s:results[s][m]['recall_pct'] for s,m in [('43','logistic'),('47','cart'),('56','cart')]},
            source='Source : notebook, tableau_comparaison_finale ; rappel attendu sur test')
        slide(pdf,'Le budget représente 4 369 revues',[
            'Avec ces trois choix de travail, nous aurions repéré environ 108,2 procédures.',
            'Les ex æquo du CART expliquent les effectifs fractionnaires.'],6,
            highlight=('108,2','procédures attendues repérées sur le test'),source='Source : resultats-rendu.json, jeu test')
        slide(pdf,'Le calendrier des bilans reste le point faible',[
            'Un bilan N−1 public peut arriver après la date où l’alerte aurait été utile.',
            'Nous ne pouvons pas encore mesurer une vraie anticipation en temps réel.'],7,
            highlight=('87,4 %','des bilans N−1 de train et validation déposés pendant N'),source='Source : notebook, contrôle chronologique')
        slide(pdf,'Le scénario économique reste à discuter',[
            'Nous avons supposé 200 € par revue et 10 000 € de valeur par procédure repérée.',
            'La banque doit nous donner ses coûts avant toute décision.'],8,
            highlight=('208 200 €','solde illustratif sur le volume du test'),source='Source : mémo client ; hypothèses non observées')
        slide(pdf,'Notre essai conforme conduit souvent à s’abstenir',[
            'La couverture observée approche 90 % sur la partie de contrôle du test.',
            'Mais les deux réponses restent possibles pour la plupart des dossiers du commerce et de la restauration.'],9,
            highlight=('91 %','d’ensembles ambigus environ en 47 et 56'),
            source='Source : resultats-rendu.json, clé conformal ; essai exploratoire')
        slide(pdf,'Nous proposons un pilote, pas un déploiement',[
            'Dater la disponibilité des bilans et tester une année future.',
            'Mesurer les coûts réels, la stabilité et l’incertitude avec une validation indépendante.'],10,
            highlight=('Étape suivante','une évaluation prospective avec revue humaine'),source='Source : rapport, limites et décision')


if __name__ == '__main__':
    source=(DOCS/'rendu.md').read_text(encoding='utf-8')
    parts=re.split(r'<!-- DOCUMENT: (\w+) -->',source)
    content=dict(zip(parts[1::2],parts[2::2]))
    document(content['rapport'],'rapport.pdf',10.8)
    document(content['memo'],'memo-client.pdf',11)
    document(content['fiche'],'fiche-individuelle-mathis.pdf',11, footer='Mathis Lucas')
    slides()
