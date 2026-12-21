"""Offline regression checks for all reviewed S19 entries and refresh fallbacks."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from planner import CODES, CODE, decode, encode, source_codes
from stage_data import REVIEW, FINAL_SOURCES
from stages import prepare_lineup, roster


ROOT = Path(__file__).resolve().parent


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8-sig'))


DATA = load('comps.json')
CATALOG = load('suyangwww.json')
UNITS = {u['id']: u for u in CATALOG['champions']}
NAMES = {u['id']: u['name'] for u in CATALOG['champions'] + CATALOG['items']}
EMBLEMS = {i['id']: i['name'].removesuffix('纹章') for i in CATALOG['items'] if i.get('kind') == 'emblem'}
REF = load('trait-reference.json')
THRESHOLDS = {v['emblem']['name'].removesuffix('纹章'): [int(t['min']) for t in v['tiers']]
              for v in REF.values() if v.get('emblem')}
for key, title in [('edm', '电子舞曲'), ('gu-feng', '国风'), ('r-b', 'R&B'),
                   ('collab', '合奏'), ('encore', '安可'), ('trickshot', '花式射手')]:
    THRESHOLDS[title] = [int(t['min']) for t in REF[key]['tiers']]


def prepare(original, data=DATA):
    return prepare_lineup(original, data, NAMES, UNITS, EMBLEMS, THRESHOLDS)


class StageTests(unittest.TestCase):
    def test_all_boards(self):
        self.assertEqual(set(REVIEW), {c['id'] for c in DATA['endgameComps']})
        self.assertEqual(len(REVIEW), 57)
        before = deepcopy(DATA)
        for original in DATA['endgameComps']:
            with self.subTest(comp=original['id']):
                c = prepare(original)
                self.assertEqual(c, prepare(original))
                stage = c['stage']
                self.assertTrue(stage['reviewed'] and stage['handoff'] and stage['statsNote'])
                self.assertTrue(6 <= len(stage['mid']) <= 7)
                self.assertEqual(len(stage['mid']), len(set(stage['mid'])))
                self.assertTrue(set(stage['mid']) <= UNITS.keys())
                self.assertFalse(set(stage['mid']) & {'smeech', 'sona', 'baron'})
                team = roster(c)
                self.assertTrue(8 <= len(team) <= 10)
                self.assertEqual(len(team), len(set(team)))
                cells = {(p['r'], p['c']) for p in c['boardLayout']}
                self.assertEqual(len(cells), len(team))
                self.assertTrue(all(0 <= r < 4 and 0 <= col < 7 for r, col in cells))
                self.assertTrue(set(c['carryItems']) <= set(team) <= UNITS.keys())
                self.assertTrue(all(k in NAMES for gear in c['carryItems'].values() for k in gear))
                decoded = list(decode(c['finalCode']))
                if c.get('akaliForm') == '真实伤害':
                    self.assertIn('akali_td', decoded)
                    decoded[decoded.index('akali_td')] = 'akali'
                    self.assertEqual(c['counts']['K/DA'], 0)
                self.assertEqual(decoded, team)
                for key in ('earlyTip', 'warning', 'unlockTip', 'positionTip', 'playstyle'):
                    self.assertFalse(CODE.search(c[key]))
                self.assertFalse(CODE.search(' '.join(c['levelTimeline'])))
                if 'smeech' in team:
                    tmp = stage['unlockTeam']
                    self.assertEqual(len(set(tmp['team'])), 9)
                    self.assertGreaterEqual(len(tmp['traits']), 9)
                    self.assertFalse(set(tmp['team']) & {'smeech', 'sona'})
                if c['id'] in FINAL_SOURCES:
                    src = original['sourceRanks'][FINAL_SOURCES[c['id']]]
                    for key in ('boardLayout', 'carryItems', 'avgPlace', 'winRate'):
                        self.assertEqual(c[key], src[key])
                    self.assertEqual(c['top4Rate'], src['top4'])
        self.assertEqual(before, DATA)

    def test_zeri(self):
        original = next(c for c in DATA['endgameComps'] if c['id'] == 'jazz_zeri_rell')
        c = prepare(original)
        old = decode('0240041142d3f444942243a44342a000TFTSet19')
        self.assertEqual(set(old) - set(roster(c)), {'graves'})
        self.assertEqual(set(roster(c)) - set(old), {'nasus'})
        self.assertIn('44a', c['finalCode'])
        self.assertEqual(c['codeAdded'], ['nasus'])
        self.assertEqual(c['codeRemoved'], ['graves'])
        self.assertEqual(set(c['stage']['mid']), set('nasus jax galio swain lucian ezreal'.split()))
        self.assertEqual(set(c['stage']['unlockTeam']['team']) - set(roster(c)), {'olaf', 'locke'})

    def test_special_cases(self):
        rows = {c['id']: prepare(c) for c in DATA['endgameComps']}
        sona = rows['sona_17']
        self.assertEqual(len(roster(sona)), 10)
        self.assertFalse(sona['stage']['stable'])
        self.assertIn('10 级', dict(sona['stage']['conditions'])['sona'])
        self.assertIn('akali', decode(rows['kda_reroll']['finalCode']))
        self.assertIn('akali_td', decode(rows['truedamage_yasuo']['finalCode']))
        self.assertIn('原 8 人阵', rows['imp_alune_8c3618']['stage']['statsNote'])
        self.assertIn('天才纹章', [NAMES[k] for k in rows['imp_alune_bc9bc2']['carryItems']['amumu']])
        self.assertNotIn('目标 7 人口成型', rows['imp_bard_c3b887']['unlockTip'])
        self.assertIn('baron', roster(rows['prodigy_malzahar']))

    def test_stale_data(self):
        for key in ('unknown', 'roster', 'source', 'transition'):
            data = deepcopy(DATA)
            original = next(c for c in data['endgameComps'] if c['id'] == 'sona_17')
            if key == 'unknown':
                original['id'] = 'unseen'
            elif key == 'roster':
                original['boardLayout'][0]['id'] = 'bard'
            elif key == 'source':
                original['sourceRanks']['tuding']['boardLayout'].pop()
            else:
                data['transitions'] = []
            c = prepare(original, data)
            self.assertFalse(c['stage']['reviewed'])
            self.assertFalse(c['finalCode'])
            self.assertEqual(roster(c), roster(original))

    def test_planner(self):
        self.assertEqual(set(CODES), set(UNITS) | {'akali_td'})
        self.assertEqual(len(set(CODES.values())), len(CODES))
        for unit in CODES:
            self.assertEqual(decode(encode([unit])), (unit,))
        self.assertEqual(encode(['akali', 'akali_td']), '')
        self.assertEqual(encode(['zeri', 'zeri']), '')
        self.assertFalse(decode('02' + 'fff' * 10 + 'TFTSet19'))
        self.assertFalse(decode(encode(['zeri']).replace('Set19', 'Set18')))
        self.assertEqual(source_codes({'url': 'https://example.test/' + encode(['zeri'])}), [encode(['zeri'])])


if __name__ == '__main__':
    unittest.main()
