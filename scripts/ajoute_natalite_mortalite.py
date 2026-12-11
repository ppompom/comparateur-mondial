#!/usr/bin/env python3
"""Ajoute au comparateur le groupe « Natalité et mortalité » (6 indicateurs).

Sources officielles, interrogées par leurs API :
- Banque mondiale (WDI) : SP.DYN.CBRT.IN, SP.DYN.CDRT.IN, dernière année connue ;
- OMS, Global Health Estimates : taux bruts de décès pour 100 000 habitants,
  deux sexes, tous âges, dernière année disponible.
Usage : python3 scripts/ajoute_natalite_mortalite.py   (réécrit index.html)
"""
import json, sys, urllib.request, urllib.parse, pathlib

PAGE = pathlib.Path(__file__).resolve().parent.parent / 'index.html'
GROUPE = 'Natalité et mortalité'
APRES = 'forets_pct'          # le groupe est inséré après cet indicateur
WB = [('natalite', 'Taux de natalité (naissances pour 1 000 habitants)', 'SP.DYN.CBRT.IN', 'Natalité'),
      ('mortalite', 'Taux de mortalité (décès pour 1 000 habitants)', 'SP.DYN.CDRT.IN', 'Mortalité')]
OMS = [('deces_cardiovasculaires', 'Décès par maladies cardiovasculaires (pour 100 000 habitants)', 1100, 'Cardiovasculaire'),
       ('deces_cancers', 'Décès par cancers (pour 100 000 habitants)', 610, 'Cancers'),
       ('deces_suicides', 'Décès par suicide (pour 100 000 habitants)', 1610, 'Suicides'),
       ('deces_route', 'Décès par accident de la route (pour 100 000 habitants)', 1530, 'Route')]

def lit(url):
    with urllib.request.urlopen(url, timeout=180) as r:
        return json.load(r)

def banque_mondiale(code):
    d = lit(f'https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=20000&mrv=8')
    out = {}
    for r in d[1]:
        iso, v = r['countryiso3code'], r['value']
        if v is not None and (iso not in out or int(r['date']) > out[iso][1]):
            out[iso] = [round(v, 2), int(r['date'])]
    return out

def oms(codes):
    base = 'https://xmart-api-public.who.int/DEX_CMS/GHE_FULL?'
    an = lit(base + urllib.parse.urlencode({'$orderby': 'DIM_YEAR_CODE desc', '$top': 1, '$select': 'DIM_YEAR_CODE'}))['value'][0]['DIM_YEAR_CODE']
    f = (f"DIM_YEAR_CODE eq {an} and DIM_SEX_CODE eq 'TOTAL' and DIM_AGEGROUP_CODE eq 'TOTAL' and ("
         + ' or '.join(f'DIM_GHECAUSE_CODE eq {c}' for c in codes) + ')')
    url = base + urllib.parse.urlencode({'$filter': f, '$select': 'DIM_COUNTRY_CODE,DIM_GHECAUSE_CODE,VAL_DTHS_RATE100K_NUMERIC'})
    out = {c: {} for c in codes}
    while url:
        d = lit(url)
        for r in d['value']:
            if r['VAL_DTHS_RATE100K_NUMERIC'] is not None:
                out[r['DIM_GHECAUSE_CODE']][r['DIM_COUNTRY_CODE']] = [round(float(r['VAL_DTHS_RATE100K_NUMERIC']), 2), an]
        url = d.get('@odata.nextLink')
    return out, an

lignes = PAGE.read_text(encoding='utf-8').split('\n')
n = next(i for i, l in enumerate(lignes) if l.startswith('const D = '))
D = json.loads(lignes[n][len('const D = '):].rstrip(';'))
D['ind'] = [x for x in D['ind'] if x['g'] != GROUPE]          # relance sans doublon
iso = [p[0] for p in D['pays']]
nouveaux = []
for k, l, c, s in WB:
    v = banque_mondiale(c)
    D['val'][k] = [v.get(i) for i in iso]
    nouveaux.append({'k': k, 'l': l, 'u': 'pm', 'g': GROUPE, 'c': c, 's': s})
v, an = oms([c for _, _, c, _ in OMS])
for k, l, c, s in OMS:
    D['val'][k] = [v[c].get(i) for i in iso]
    nouveaux.append({'k': k, 'l': l, 'u': 'p100k', 'g': GROUPE, 'c': f'OMS GHE {c}', 's': s})
p = next(i for i, x in enumerate(D['ind']) if x['k'] == APRES) + 1
D['ind'][p:p] = nouveaux
note = f'Causes de décès : OMS, Global Health Estimates, taux bruts pour 100 000 habitants, deux sexes, tous âges, valeur {an}.'
if 'Global Health Estimates' not in D['sourcesPlus']:
    D['sourcesPlus'] = D['sourcesPlus'].rstrip() + ' ' + note
lignes[n] = 'const D = ' + json.dumps(D, ensure_ascii=False, separators=(',', ':')) + ';'
PAGE.write_text('\n'.join(lignes), encoding='utf-8')
for x in nouveaux:
    print(x['k'], sum(1 for c in D['val'][x['k']] if c), '/', len(iso), file=sys.stderr)
print(len(D['ind']), 'indicateurs ; année OMS', an, file=sys.stderr)
