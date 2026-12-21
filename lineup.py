from collections import Counter


SOURCE_NAMES = {'opgg': 'OP.GG', 'tactics': 'Tactics.tools', 'blitz': 'Blitz.gg',
                'bilibili': 'B站攻略', 'quanhuli': '犬狐狸', 'tuding': '兔顶之弈', 'linxiaobei': '林小北Lindo'}


def ranked_comp(original, names):
    comp = original.copy()
    for key, source in original['sourceRanks'].items():
        if source.get('boardLayout') != original['boardLayout'] or source.get('carryItems') != original['carryItems']:
            continue
        if not all(isinstance(source.get(k), (int, float)) for k in ('avgPlace', 'top4', 'winRate')):
            continue
        comp.update(source=SOURCE_NAMES.get(key, key), avgPlace=source['avgPlace'],
                    top4Rate=source['top4'], winRate=source['winRate'])
        if source.get('tier') in ('S', 'A', 'B'):
            comp['tier'] = source['tier']
        if original.get('earlyTip', '').startswith(('OP.GG 排位统计', 'Blitz.gg 全球', 'Tactics.tools 钻石+')):
            sample = source.get('count')
            prefix = f"{comp['source']} · {sample:,} 场。" if sample else ''
            comp['earlyTip'] = prefix + '按' + comp['playstyle'] + '节奏运营。'
        break
    else:
        comp['source'] = '综合参考（统计未匹配到相同站位和装备） · ' + original['source']
    if comp.get('positionTip', '').startswith(('前排坦克顶 1 排', '已同步 Blitz.gg')):
        roles = {'carry': '输出', 'tank': '坦克'}
        comp['positionTip'] = '，'.join(f"{roles[p['role']]} {names.get(p['id'], p['id'])} 第 {p['r'] + 1} 排" for p in comp['boardLayout'] if p.get('role') in roles)
    return comp


def trait_counts(comp, units, emblems):
    counts = Counter()
    holders = {}
    stars_unknown = False
    for pos in comp['boardLayout']:
        hero = pos['id']
        if hero in holders:
            continue
        native = set(units.get(hero, {}).get('traits', []))
        if hero == 'akali' and comp.get('akaliForm') == '真实伤害':
            native = {'真实伤害'}
        added = {emblems[item] for item in comp['carryItems'].get(hero, []) if item in emblems} - native
        holders[hero] = added
        counts.update(native | added)
        if 'K/DA' in native | added:
            counts['K/DA'] += (pos.get('star') or 1) - 1
            stars_unknown |= not pos.get('star')
    return counts, holders, stars_unknown


def trait_labels(counts, holders, stars_unknown, thresholds, priority):
    labels = []
    for trait in dict.fromkeys([*priority, *sorted(counts, key=lambda t: (-counts[t], t))]):
        total = counts[trait]
        levels = thresholds.get(trait, [])
        active = max((level for level in levels if level <= total), default=0)
        if trait == 'K/DA' and total:
            labels.append(f'K/DA {"至少" if stars_unknown else ""}{total}星' + (f'（{active}档）' if active else ''))
        elif active:
            extra = sum(trait in traits for traits in holders.values())
            detail = f'{total-extra}人+{extra}纹章' if extra else f'{total}人'
            if extra and total - extra >= active:
                detail = f'{total-extra}人，纹章可省'
            labels.append(f'{trait} {active}' + (f'（{detail}）' if extra or total != active else ''))
        elif total and not levels:
            labels.append(trait)
    return labels


def beach_variant(comp, counts, units):
    if '救生员值班中' not in comp['name'] or counts['海之歌'] != 4:
        return ''
    team = {p['id'] for p in comp['boardLayout']}
    variant = {p['id'] for p in comp['sourceRanks'].get('tactics', {}).get('boardLayout', [])}
    members = '、'.join(units[k]['name'] for k in sorted(team) if '海之歌' in units[k]['traits'])
    tips = [f'{members}共 4 人，激活 3 海之歌。救生员值班中只改变雷克顿的战斗方式。']
    if team - variant == {'taric'} and variant - team == {'vi'} and 'jax' in team and counts['电子舞曲'] == 1:
        tips.append('8 人口可按 Tactics.tools 变阵：塔里克换蔚，保留 3 海之歌和 2 主宰，蔚与贾克斯开 2 电子舞曲。')
    tips.append('想开 5 海之歌：保留原阵，给非海之歌弈子带海之歌纹章，或升 9 补一名不同的海之歌弈子。')
    return '<br>'.join(tips)
