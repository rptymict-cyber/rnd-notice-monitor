"""Public field matching only; never remove notice records."""
import json
import re
from pathlib import Path

DICTIONARY = json.loads((Path(__file__).resolve().parent.parent / 'config/keywords.json').read_text(encoding='utf-8'))


def contains(text, term):
    # Ignore spacing differences, but never match English abbreviations inside words.
    pattern = r'\s*'.join(re.escape(p) for p in term.split())
    if re.search(r'[A-Za-z]', term):
        pattern = r'(?<![A-Za-z0-9_])' + pattern + r'(?![A-Za-z0-9_])'
    if term == '관리기':
        pattern = r'(?<![가-힣])' + pattern + r'(?![가-힣])'
    return bool(re.search(pattern, text, re.I))


def classify_relevance(item):
    title, body = item.get('title', ''), item.get('summary', '') or ''
    text = title + ' ' + body
    strong = {field: terms for field, terms in DICTIONARY['strong'].items()
              if any(contains(text, term) for term in terms)}
    weak = {field: terms for field, terms in DICTIONARY['weak'].items()
            if any(contains(text, term) for term in terms)}
    # TIM is ambiguous outside agricultural machinery / ISOBUS.
    if not any(contains(text, x) for x in ['ISOBUS', '농기계', '농업기계']):
        weak.pop('TIM', None)
    matches = {**strong, **weak}
    score = sum(4 * any(contains(title, t) for t in terms)
                + 2 * any(contains(body, t) for t in terms) for terms in matches.values())
    fields = list(strong)
    if weak:
        fields.append('농업 연관기술' if any(contains(text, x) for x in DICTIONARY['agriculture_context']) else '연관기술')
    relevant = bool(strong) or len(weak) >= 2 or bool(weak) and any(contains(text, x) for x in DICTIONARY['agriculture_context'])
    if not relevant and any(contains(title, x) for x in DICTIONARY['check']):
        relevant = 'check'
    if any(contains(title, x) for x in DICTIONARY['exclude']):
        relevant = False
    if item.get('manual'):
        relevant = True
    return dict(matched_keywords=fields, relevant=relevant, relevance_score=score)


def annotate(items):
    for item in items:
        item.update(classify_relevance(item))
