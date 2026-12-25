"""Reusable character metadata validation; no inferred biography or model edits."""
import math
import re


def need(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def validate_profile(profile, source_hashes, confirmation_hash):
    need(isinstance(profile, dict) and profile.get('schema') == 'kfa-character-profile-1', '角色档案schema无效')
    need(text(profile.get('character_id')) and text(profile.get('name')), '缺稳定角色ID/名称')
    need(type(profile.get('revision')) is int and profile['revision'] > 0, '角色修订号无效')
    sources = profile.get('source_sha256s')
    need(isinstance(sources, list) and sources and all(sha(s) and s in source_hashes for s in sources), '角色档案原作来源已变化或未登记')
    need(sha(profile.get('confirmation_sha256')) and profile['confirmation_sha256'] == confirmation_hash, '角色档案确认记录已变化')
    facts = profile.get('facts')
    need(isinstance(facts, dict) and all(k in facts for k in ['occupation_or_function', 'story_height_cm']), '缺职业/功能或故事尺寸字段')
    for key, fact in facts.items():
        need(isinstance(fact, dict) and fact.get('status') in ['confirmed', 'proposed', 'unknown'], '角色事实状态无效')
        need(text(fact.get('evidence')), '角色事实缺来源/未知原因')
        status, value = fact['status'], fact.get('value')
        if status == 'unknown':
            need(value is None, '未知事实不能伪装成已知值')
            continue
        need(fact.get('basis') in ['user', 'measurement', 'observation', 'inference'], '角色事实依据无效')
        need(status != 'confirmed' or fact['basis'] == 'user', '身份设定确认须有用户依据')
        if key.endswith('_cm'):
            need(type(value) in [int, float] and math.isfinite(value) and value > 0, '角色厘米尺寸无效')
        else:
            need(text(value) or (isinstance(value, list) and value and all(text(v) for v in value)), '角色事实值为空或类型无效')
    need(isinstance(profile.get('model_measurements', {}), dict), '模型测量记录无效')
    changes = profile.get('changes', [])
    need(isinstance(changes, list), '角色变更记录无效')
    for row in changes:
        need(isinstance(row, dict) and type(row.get('revision')) is int and 1 < row['revision'] <= profile['revision'] and
             all(text(row.get(k)) for k in ['reason', 'evidence']) and isinstance(row.get('fields'), list) and row['fields'] and
             all(text(k) for k in row['fields']), '角色变更缺修订/原因/用户依据/变更字段')
    if profile['revision'] > 1:
        need(any(c['revision'] == profile['revision'] for c in changes), '角色新修订缺变更记录')
    return profile


def validate_cast(cast):
    need(isinstance(cast, dict) and cast.get('schema') == 'kfa-character-profiles-1', '角色档案清单schema无效')
    rows = cast.get('characters')
    need(isinstance(rows, list) and rows, '角色档案清单为空')
    actors = set()
    for row in rows:
        need(isinstance(row, dict) and text(row.get('actor_ref')) and row['actor_ref'] not in actors, '角色调用标识为空或重复')
        actors.add(row['actor_ref'])
        for key, prefix in [('profile_artifact', 'character-profile:'), ('confirmation_artifact', 'character-profile-confirmation:')]:
            need(text(row.get(key)) and row[key].startswith(prefix), '角色档案缺真实文件/确认引用')
    return rows
