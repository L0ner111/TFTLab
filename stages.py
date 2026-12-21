"""Reviewed S19 stages, with source selection and explicit statistics scope.

The snapshot stays intact. Apply on every load and refresh. Unknown rosters
remain visibly unreviewed, so a future update cannot inherit a stale review.
"""
from copy import deepcopy
from hashlib import sha256
import json

from lineup import ranked_comp, trait_counts, trait_labels, beach_variant, SOURCE_NAMES
from planner import attach_code
from stage_data import REVIEW, FINAL_SOURCES, SOURCE_SIGNATURES, TRANSITION_ROSTERS, SMEECH_BRIDGES, UPDATED_REVIEW, GUIDE_KEYS, GUIDE_SIGNATURES


def roster(comp):
    return [p['id'] for p in comp['boardLayout']]


def signature(source):
    payload = {k: source.get(k) for k in ('boardLayout', 'carryItems', 'positionTip')}
    return sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


UNLOCKS = {
    'kobuko': '两星吉格斯携带至少一件装备。',
    'ashe': '一名海之歌弈子携带两件装备。',
    'lulu': '激活高能流行期间，该羁绊弈子累计施法 10 次。',
    'samira': '一名古典乐、非主流或花式射手弈子携带两件装备。',
    'seraphine': '第二阶段选秀前刷新商店 4 次。',
    'tristana': '激活高能流行期间获得 5 次击杀。',
    'evelynn': '上场 3 名不同的 K/DA 或非主流弈子。',
    'tibbers': '两星安妮携带至少一件装备。',
    'alistar': '7 级及以上，给术师或射手定位的弈子携带锁子甲。',
    'alune': '7 级及以上，上场 4 名不同的心之钢或天才弈子。',
    'jinx': '7 级及以上，一名离子火花或音乐制作人弈子携带三件装备。',
    'kayle': '7 级及以上，上场 4 名不同的五杀乐队或迅击鼓手。',
    'thresh': '敌人累计受古典乐沉醉影响 275 秒。',
    'vayne': '7 级及以上，摇滚恶魔或花式射手的不同弈子星级合计达到 5 星。',
    'wukong': '上场霞期间，友军累计造成 25000 伤害。',
    'yasuo': '7 级及以上，真实伤害或舞者的不同弈子星级合计达到 6 星。',
    'zac': '7 级及以上，上场 5 名不同的海之歌或主宰弈子。',
    'aphelios': '拥有两星拉露恩或两星永恩。',
    'baron': '收齐男爵乐团的五名成员，或最强玛尔扎哈累计造成 60000 伤害。',
    'gwen': '离子火花粉丝累计应援 250 次。',
    'janna': '上场霞期间累计获得 25 金币利息。',
    'leesin': '上场霞期间累计对玩家造成 40 伤害。',
    'mordekaiser': '不同五杀乐队弈子的星级合计达到 9 星。',
    'pyke': '7 级及以上，战斗结束时拥有至少 85 金币。',
    'rakan': '8 级及以上连续赢 4 个回合，或连续输 3 个回合。',
    'smeech': '9 级及以上，激活至少 9 个非唯一羁绊。解锁前可用过渡区的临时名单。',
    'sona': '10 级及以上，合奏弈子在玩家战斗中累计触发灵感 20 次。',
    'taliyah': '每种费用各一名弈子在开战时站上海之歌格子。',
    'teemo': '累计获得 900 高能流行热度。',
    'vladimir': '8 级及以上，开战时前两排合计只放一名弈子。解锁回合后恢复正常站位。',
}

# Explicit corrections to stage text whose published snapshot conflicted
# with its own board. Unlock requirements are rendered from UNLOCKS above.
TEXT_FIXES = {
    'sona_17': {
        'playstyle': '合奏运营，10 人口娑娜成型示例',
        'earlyTip': '本局能较早开出合奏且经济、血量允许时再走。合奏成员每局变化，过渡时按本局名单调整。',
        'warning': '此十人站位来自来源示例，不保证覆盖本局的 3/5 合奏。按本局合奏名单调整非核心前排后，需要重新核对羁绊。',
    },
    'jazz_zeri_rell': {
        'earlyTip': '用心之钢、护卫和爵士乐过渡，伊泽瑞尔携带泽丽的物理装备。经济和血量允许时冲 9。',
        'warning': '最终名单使用内瑟斯。原来源码中的格雷福斯与该棋盘不符，已替换为内瑟斯。',
    },
    'prodigy_malzahar': {
        'warning': '男爵和迦娜均需先完成各自解锁。未完成时沿用无男爵八人稳血名单，不能直接照终盘找锁定棋子。',
    },
    'juggernaut_vayne': {
        'unlockTip': '薇恩、派克和扎克的任务需要分别满足，攒到 85 金币只满足派克的经济条件。',
    },
    'pentakill_morde': {
        'playstyle': '8 人口七五杀稳血，9 人口补洛克',
        'earlyTip': '先升五杀乐队弈子星级并完成凯尔、莫德凯撒解锁，8 级搜前排和输出质量，经济允许再上 9。',
        'warning': '洛克的五杀乐队纹章是来源装备配置。无纹章时其余七名原生五杀弈子仍能开七五杀，不把洛克计入五杀人数。',
    },
    'hero_kennen_electric': {
        'unlockTip': '需要专属强化【他是电 他是光】。八人阵由六护卫和三真实伤害组成，后期先保证质量。',
    },
    'juggernaut_ashe': {
        'levelTimeline': ['前期解锁艾希并积累经济', '3-2 附近升 6，慢搜艾希、安妮和前排三星', '7 级完成扎克解锁任务', '8 级补约里克，形成终盘八人阵'],
    },
    'jazz_jinx': {
        'unlockTip': '先完成金克丝解锁。史密奇要在 9 级且已激活九个非唯一羁绊时才能解锁，不把尚未上场的史密奇计入。',
    },
    '7_sea_shanty': {
        'levelTimeline': ['前期用海之歌过渡并解锁艾希', '7 级完成扎克任务', '8 级先用终盘除悠米外的八人稳血', '9 级补携带海之歌纹章的悠米，完成九人终盘'],
    },
}


def midstage(original, data, review, units):
    spec = review[1]
    if spec == '@base':
        return roster(original), '原收录慢搜核心，三星为目标，尚未追出时先用两星'
    if spec.startswith('tr_'):
        source = next((c for c in data.get('transitions', []) if c['id'] == spec), None)
        if source and ' '.join(roster(source)) == TRANSITION_ROSTERS.get(spec):
            return roster(source), '内置过渡模板，仅作打工示例，不对应终盘统计'
        return [], '过渡模板已变更，待重新核对'
    team = spec.split()
    return (team, '建议过渡名单，不对应独立统计') if set(team) <= units.keys() else ([], '过渡名单与弈子数据不兼容')


def unlock_smeech(comp, units, emblems, thresholds):
    team = SMEECH_BRIDGES.get(comp['id'], '').split()
    trial = dict(comp, boardLayout=[dict(id=k) for k in team])
    counts, _, _ = trait_counts(trial, units, emblems)
    active = [k for k, levels in thresholds.items() if levels and counts[k] >= min(levels)]
    if len(active) >= 9 and len(set(team)) == 9 and 'smeech' not in team:
        return dict(team=team, traits=active, note='临时名单示例，仅用于完成任务。解锁后换回终盘。')
    return dict(team=[], traits=[], note='按本局羁绊面板确认激活九个非唯一羁绊，终盘自身不保证能直接解锁。')


def prepare_lineup(original, data, names, units, emblems, thresholds):
    comp = deepcopy(original)
    for key in ('stage', 'finalCode', 'codeNote', 'codeRemoved', 'codeAdded', 'akaliForm'):
        comp.pop(key, None)
    review = next((entry for entry in (REVIEW.get(comp['id']), UPDATED_REVIEW.get(comp['id']))
                   if entry and sorted(entry[0].split()) == sorted(roster(original))), None)
    digest = sha256(json.dumps({k: original.get(k) for k in GUIDE_KEYS}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    reviewed = bool(review) and digest in GUIDE_SIGNATURES.get(comp['id'], [])
    final_source = FINAL_SOURCES.get(comp['id']) if reviewed else None
    source = comp['sourceRanks'].get(final_source, {})
    if final_source and signature(source) != SOURCE_SIGNATURES[comp['id']]:
        reviewed = False
    mid, mid_note = midstage(original, data, review, units) if reviewed else ([], '新名单待逐套复核')
    if not mid:
        reviewed = False
    origin = '原收录站位'
    if reviewed and final_source:
        for key in ('boardLayout', 'carryItems', 'positionTip'):
            comp[key] = deepcopy(source[key])
        origin = SOURCE_NAMES[final_source] + '完整成型站位'
    suggested = reviewed and comp['id'] == 'imp_alune_8c3618'
    if suggested:
        comp['boardLayout'].append(dict(id='drmundo', r=0, c=1))
        comp['positionTip'] = '奎桑提、蕾欧娜、盖伦与蒙多医生放前排，阿狸和拉露恩分站后排，近战永恩与佛耶戈按对位前移。'
        origin = '建议九人补位，来源仅有八人站位'
    comp = ranked_comp(comp, names)
    attach_code(comp, original)
    if reviewed:
        comp.update(deepcopy(TEXT_FIXES.get(comp['id'], {})))
        if comp['unlockTip'].startswith(('目标 ', '核心羁绊 ', '核心围绕 ')):
            comp['unlockTip'] = ''
        if comp['id'] == 'rock_aurora':
            comp['warning'] = '8 级先用阿萝拉和阿利斯塔稳血，锁子甲优先完成解锁任务。9 级解锁史密奇后再换成终盘。'
        if comp['id'] == 'juggernaut_vayne':
            comp['playstyle'] = '7 级分开完成三项解锁，8 级稳血，9 级补纳尔'
            comp['levelTimeline'] = ['3-2 升 6', '7 级按任务分别解锁薇恩、派克和扎克', '8 级搜核心两星']
        if comp['id'] == 'jazz_zeri_rell':
            comp['levelTimeline'] = ['3-2 升 6，用伊泽瑞尔过渡', '4-1 升 7 补巴德', '4-2 升 8 做弗拉基米尔任务', '5-2 左右升 9，先做史密奇任务，再换终盘']
        if comp['id'] == 'prodigy_malzahar':
            comp['unlockTip'] = '男爵和迦娜未解锁时，以过渡区的无男爵八人阵为准。'
        if comp['id'] == 'imp_alune_8c3618':
            comp['earlyTip'] = '先用天才过渡，7 级解锁拉露恩，8 级搜阿狸和盖伦，两星后再考虑上 9。'
        if comp['id'] == 'juggernaut6_vayne':
            comp['levelTimeline'] = ['7 级分别解锁薇恩、扎克', '8 级先使用不含蔚的八人阵', '9 级补蔚，凑齐六主宰']
    count = len(roster(comp))
    identical = next((key for key, s in comp['sourceRanks'].items()
                      if s.get('boardLayout') == comp['boardLayout'] and s.get('carryItems') == comp['carryItems']
                      and all(isinstance(s.get(k), (int, float)) for k in ('avgPlace', 'top4', 'winRate'))), None)
    if identical:
        stats_note = f'上方统计对应 {SOURCE_NAMES.get(identical, identical)} 的 {count} 人站位与装备，过渡阵不沿用这组数据。'
    elif suggested:
        stats_note = f'上方统计仅对应原 {len(roster(original))} 人阵，建议的 {count} 人终盘暂无独立统计。'
    else:
        stats_note = '上方为综合参考统计，未匹配到与当前站位、装备完全一致的来源样本。'
    if not comp['finalCode']:
        reviewed = False
    if not reviewed:
        comp['finalCode'] = ''
        comp['codeNote'] = '名单或来源已有变化，成型阶段待复核，暂不提供终盘码。'
    conditions = [(k, UNLOCKS[k]) for k in dict.fromkeys(mid + roster(comp)) if k in UNLOCKS]
    if 'akali' in roster(comp):
        conditions.append(('akali', '累计获得 320 真实伤害贵气，且未解锁 K/DA 阿卡丽。' if comp.get('akaliForm') == '真实伤害'
                           else '不同 K/DA 弈子星级合计达到 12，且未解锁真实伤害阿卡丽。'))
    comp['stage'] = dict(reviewed=reviewed, mid=mid, midNote=mid_note,
                         finalNote=origin, suggested=suggested, statsNote=stats_note,
                         handoff=review[2] if reviewed else '此名单未完成阶段核对，不能据此认定为最终阵容。',
                         stable=roster(original) if reviewed and comp['id'] not in ('sona_17', 'truedamage_yasuo')
                         and set(roster(original)) not in (set(roster(comp)), set(mid)) else [],
                         conditions=conditions)
    counts, holders, unknown = trait_counts(comp, units, emblems)
    comp['counts'] = counts
    comp['labels'] = trait_labels(counts, holders, unknown, thresholds, comp['keyTraits'])
    comp['variant'] = beach_variant(comp, counts, units)
    if reviewed and 'smeech' in roster(comp):
        comp['stage']['unlockTeam'] = unlock_smeech(comp, units, emblems, thresholds)
    if reviewed and not suggested and count != len(roster(original)):
        comp['levelTimeline'].append(f'后续按阶段说明升至 {count} 人口，补齐本页成型名单')
    correct_strategy(comp, names)
    return comp


# Name/carry conflicts were checked against the matching live roster and roles.
# Kept separate from the raw source so online refreshes preserve these corrections.
def correct_strategy(c, names):
    if not c['stage']['reviewed']:
        return
    key = c['id']
    replacements = {
        'imp_kennen_05b66a': ('护卫莉莉娅（我又蹦又唱）', '5 级慢搜', '先拿到【我又蹦又唱】再玩，追莉莉娅与前排三星，7 级补蕾欧娜，8 级补蔚。'),
        'imp_tibbers_49d598': ('离子伊莉丝（齿痕）', '5 级慢搜', '先拿到【齿痕】再追伊莉丝，安妮带装解锁提伯斯，7 级解锁金克丝后升人口补高费。'),
        'imp_elise_c4c7f6': ('离子金克丝格温（来源误标伊莉丝）', '速 8 后升 9', '安妮带装解锁提伯斯，7 级解锁金克丝，8 级补质量，9 级补齐终盘。此名单没有伊莉丝专属强化的主 C 装备配置。'),
        'imp_annie_21bbec': ('主宰奥拉夫（来源误标卡尔萨斯）', '5 级慢搜', '需【狂斧渐强音】，先追奥拉夫与塔里克，7 级解锁扎克后升 8 补齐。卡尔萨斯只作辅助。'),
        'ionic_gwen': ('离子金克丝格温', '8 级稳血，9 级成型', '安妮带装解锁提伯斯，7 级解锁金克丝，8 级稳血，9 级补齐并完成格温任务。'),
        'juggernaut_ashe': ('海之歌主宰艾希', '6 级慢搜', '先给海之歌棋子携带两件装备解锁艾希，6 级追艾希和安妮，7 级解锁扎克，8 级补约里克。'),
        'classical_jhin': ('古典乐烬', '8 级稳血，9 级成型', '莎弥拉带物理装备，烈娜塔带法系装备过渡，积累古典乐沉醉时间解锁锤石。8 级找两星核心后再上 9。'),
        'jazz_jinx': ('爵士金克丝', '8 级稳血，9 级成型', '芸阿娜带物理装备过渡并完成金克丝任务，8 级搜核心两星，9 级完成史密奇任务后换入。'),
        'imp_graves_f1fa44': ('主宰薇恩', '9 级成型', '用德莱文带物理装备过渡，7 级分别完成薇恩、扎克和派克任务，8 级稳血后升 9。'),
        'imp_ziggs_cb2a27': ('高能流行萨勒芬妮', '低费慢搜后升人口', '先追低费前排与萨勒芬妮，提莫未解锁时沿用打工输出，叠到 900 热度后换入。'),
        'truedamage_yasuo': ('真实伤害赛娜阿卡丽', '8 人口成型', '真实伤害开局积累贵气，赛娜输出、阿木木主坦，完成任务后换入亚索和真实伤害阿卡丽。'),
        'pentakill_morde': ('五杀凯尔莫德凯撒', '8 级稳血，9 级补洛克', '完成凯尔与莫德凯撒解锁，8 级先用原八人阵稳血，9 级补洛克。来源配置含洛克的五杀乐队纹章。'),
    }
    if key in replacements:
        c['name'], c['playstyle'], c['earlyTip'] = replacements[key]
    if key == 'imp_kennen_05b66a':
        c['unlockTip'] = c['warning'] = '需要【我又蹦又唱】，原来源名称误标为凯南强化，实际装备与主 C 为莉莉娅。'
        c['stage']['handoff'] = replacements[key][2]
        c['levelTimeline'] = ['3-1 附近到 5 级', '5 级慢搜莉莉娅与前排三星', '核心三星后升人口', '7 级补蕾欧娜，8 级补蔚']
    if key == 'imp_tibbers_49d598':
        c['unlockTip'] = c['warning'] = '需要【齿痕】，原来源名称误标为安妮，实际输出配置为伊莉丝。'
        c['stage']['handoff'] = replacements[key][2] + ('9 级补努努和威朗普。' if len(roster(c)) == 9 else '8 级补齐终盘。')
        c['levelTimeline'] = ['5 级慢搜伊莉丝三星', '安妮带装解锁提伯斯', '7 级完成金克丝任务', f"升至 {len(roster(c))} 级补齐终盘"]
    if key in ('imp_elise_c4c7f6', 'imp_annie_21bbec'):
        c['unlockTip'] = c['warning'] = '来源名称、主 C 或条件冲突，本条只保留修正后的阶段资料，不参与自动推荐。'
        c['stage']['handoff'] = replacements[key][2]
    roles = {
        'imp_olaf_123005': ('olaf', 'taric'),
        'imp_annie_21bbec': ('olaf', 'taric'),
        'imp_sett_643ebe': ('sett', 'leona'),
    }
    if key in roles:
        carry, tank = roles[key]
        # Move melee carries to a vacant forward cell, keeping all tanks forward.
        a = next(p for p in c['boardLayout'] if p['id'] == carry)
        if a['r'] > 1:
            occupied = {(p['r'], p['c']) for p in c['boardLayout']}
            a['r'], a['c'] = next((r, col) for r in (0, 1) for col in (3, 2, 4, 1, 5, 0, 6) if (r, col) not in occupied)
        for p in c['boardLayout']:
            p.pop('role', None)
            if p['id'] in (carry, tank):
                p['role'] = 'carry' if p['id'] == carry else 'tank'
        c['positionTip'] = '，'.join(('主 C ' if p['id'] == carry else '主坦 ') + names[p['id']] + ' 第 ' + str(p['r']+1) + ' 排' for p in c['boardLayout'] if p.get('role'))

    if key in ('imp_mordekaiser_3e9bd3', 'imp_graves_f1fa44') and len(roster(c)) == 9:
        c['levelTimeline'].append('8 级先稳血，升至 9 级补齐终盘')
    if key == 'imp_ziggs_cb2a27':
        c['levelTimeline'].append(f"升至 {len(roster(c))} 级，按热度任务进度换入提莫")
    if key == 'imp_lillia_d3b816':
        c['warning'] = '需【我又蹦又唱】。来源装备另含 K/DA 纹章，缺少纹章时按实际星级重新核对羁绊。'
