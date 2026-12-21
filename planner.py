"""S19 team planner: ten 3-digit slots, no positioning or equipment.

Unit IDs: Tactics.tools Set 19 data (ap.tft.tools/static/s19/data.js,
units.*.code, checked 2026-12-21). Not the numeric chessId from Data Dragon.
"""
import re

CODES = {
    'ahri': '3e9', 'akali': '3ec', 'akali_td': '3ea', 'alistar': '3ed',
    'alune': '3ee', 'amumu': '3ef', 'annie': '3f0', 'aphelios': '3f1',
    'ashe': '3f2', 'aurora': '3f3', 'bard': '3f4', 'baron': '3f5',
    'braum': '3f6', 'briar': '3f7', 'camille': '3f8', 'draven': '3fa',
    'drmundo': '3fb', 'ekko': '3fc', 'elise': '3fd', 'evelynn': '3fe',
    'ezreal': '3ff', 'galio': '400', 'garen': '401', 'gnar': '402',
    'gragas': '403', 'graves': '449', 'gwen': '404', 'illaoi': '405',
    'janna': '406', 'jax': '407', 'jhin': '408', 'jinx': '409',
    'kaisa': '40a', 'karthus': '40b', 'katarina': '40c', 'kayle': '40d',
    'kayn': '40e', 'kennen': '40f', 'kobuko': '410', 'ksante': '411',
    'leesin': '44f', 'leona': '412', 'lillia': '413', 'locke': '414',
    'lucian': '415', 'lulu': '416', 'lux': '417', 'malzahar': '418',
    'mel': '419', 'missfortune': '41a', 'mordekaiser': '44b', 'nasus': '44a',
    'neeko': '41c', 'nidalee': '41d', 'nunu': '41e', 'olaf': '447',
    'pyke': '420', 'qiyana': '421', 'rakan': '448', 'rell': '422',
    'renata': '423', 'renekton': '424', 'samira': '425', 'senna': '426',
    'seraphine': '427', 'sett': '428', 'shyvana': '429', 'smeech': '42a',
    'sona': '42c', 'swain': '42d', 'syndra': '42e', 'taliyah': '42f',
    'taric': '430', 'teemo': '431', 'thresh': '432', 'tibbers': '433',
    'tristana': '434', 'twistedfate': '435', 'varus': '436', 'vayne': '437',
    'vi': '438', 'viego': '439', 'vladimir': '43a', 'wukong': '43b',
    'xayah': '43c', 'yasuo': '43d', 'yone': '43e', 'yorick': '43f',
    'yunara': '440', 'yuumi': '441', 'zac': '442', 'zeri': '443',
    'ziggs': '444', 'zoe': '445',
}
BY_SLOT = {v: k for k, v in CODES.items()}
CODE = re.compile(r'[0-9a-z]{32}TFTSet\d+', re.I)
EMBEDDED = re.compile(r'(?:(?:云顶码|阵容码|阵容代码)\s*[:：]?\s*)?' + CODE.pattern, re.I)


def decode(code):
    if not re.fullmatch(r'02[0-9a-f]{30}TFTSet19', code, re.I):
        return ()
    slots = [code[i:i+3].lower() for i in range(2, 32, 3)]
    team = tuple(BY_SLOT.get(slot) for slot in slots if slot != '000')
    if None in team or len(set(team)) != len(team) or {'akali', 'akali_td'} <= set(team):
        return ()
    return team


def encode(team):
    if not 1 <= len(team) <= 10 or any(k not in CODES for k in team):
        return ''
    code = '02' + ''.join(CODES[k] for k in team).ljust(30, '0') + 'TFTSet19'
    return code if decode(code) == tuple(team) else ''


def source_codes(original):
    codes = set()
    for source in [original, *original.get('sourceRanks', {}).values()]:
        if source.get('compCode'):
            codes.add(source['compCode'])
        for key in ('earlyTip', 'unlockTip', 'warning', 'positionTip', 'note', 'playstyle', 'url'):
            codes.update(CODE.findall(source.get(key) or ''))
        for line in source.get('levelTimeline', []):
            codes.update(CODE.findall(line))
    return sorted(codes)


def attach_code(comp, original):
    """Use only the visible final board, never a code from a different variant."""
    for key in ('earlyTip', 'unlockTip', 'warning', 'positionTip', 'playstyle'):
        comp[key] = EMBEDDED.sub('', comp.get(key, '')).strip()
    comp['levelTimeline'] = [EMBEDDED.sub('', line).strip() for line in comp['levelTimeline']]
    team = [p['id'] for p in comp['boardLayout']]
    if 'akali' in team:
        forms = {'真实伤害', 'K/DA'}.intersection(comp['keyTraits'])
        if len(forms) != 1:
            comp['finalCode'] = ''
            comp['codeNote'] = '阿卡丽形态待核对，暂不提供阵容码。'
            return
        comp['akaliForm'] = forms.pop()
        if comp['akaliForm'] == '真实伤害':
            team[team.index('akali')] = 'akali_td'
    code = encode(team)
    comp['finalCode'] = code
    codes = source_codes(original)
    if code and codes and any(set(decode(old)) != set(team) for old in codes):
        comp['codeNote'] = '部分来源码属于其他名单或含错误，已统一按上图重建。'
        if len(codes) == 1 and decode(codes[0]):
            old = set(decode(codes[0]))
            comp['codeRemoved'] = sorted(old - set(team))
            comp['codeAdded'] = sorted(set(team) - old)
