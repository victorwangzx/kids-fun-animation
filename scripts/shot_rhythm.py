"""Validate the author-confirmed scale rhythm and close-up duties."""
SCALES = frozenset(('远景', '全景', '中景', '近景', '特写'))
DUTIES = frozenset(('冲突', '思考（微表情）'))


def validate_shot_rhythm(spec, shots):
    validate_eyelines(spec, shots)
    mode = spec.get('shot_rhythm_mode')
    if mode is None:
        return  # Already approved files without the newer policy remain readable.
    if mode != 'adjacent-distinct-v1':
        raise ValueError('未知景别节奏模式')
    previous = None
    for shot in shots:
        actual = shot.get('scale')
        identifier = shot.get('id')
        if actual not in SCALES:
            raise ValueError(f'{identifier} 的景别须为远景、全景、中景、近景或特写；机位角度另记')
        if previous and actual == previous.get('scale'):
            raise ValueError(f'{previous["id"]}→{identifier}相邻景别均为{actual}；须用可见尺度变化形成节奏')
        duty = shot.get('closeup_role')
        if actual == '特写' and duty not in DUTIES:
            raise ValueError(f'{identifier}特写须承担冲突或思考（微表情）')
        if actual != '特写' and duty is not None:
            raise ValueError(f'{identifier}没有使用特写，不能登记特写职责')
        previous = shot

def validate_eyelines(spec, shots):
    required = spec.get('required_pov_observers', [])
    if not isinstance(required, list) or any(not isinstance(actor, str) or not actor.strip() for actor in required):
        raise ValueError('required_pov_observers 须列出实际角色名')
    if len(set(required)) != len(required):
        raise ValueError('required_pov_observers 存在重复角色')
    fields = {'observer', 'subject', 'look_shot', 'reaction_shot'}
    observers = set()
    for i, shot in enumerate(shots):
        if 'eyeline' not in shot:
            continue
        link = shot['eyeline']
        if not isinstance(link, dict) or set(link) != fields or any(
                not isinstance(value, str) or not value.strip() for value in link.values()):
            raise ValueError(f"{shot['id']} 主观镜头需标明观察者、被观察对象、视线镜头和反应镜头")
        if link['observer'] == link['subject']:
            raise ValueError(f"{shot['id']} 的观察者和被观察对象重复")
        if i == 0 or i == len(shots) - 1 or (link['look_shot'], link['reaction_shot']) != (
                shots[i - 1]['id'], shots[i + 1]['id']):
            raise ValueError(f"{shot['id']} 的前后镜头须承接角色视线与反应")
        observers.add(link['observer'])
    if set(required) - observers:
        raise ValueError('缺角色主观镜头：' + '、'.join(sorted(set(required) - observers)))
