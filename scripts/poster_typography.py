"""Poster typography preflight; stdlib SFNT names, not license or visual approval."""
import json
from pathlib import Path
import re
import struct


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def font_names(path):
    data = Path(path).read_bytes()
    ensure(len(data) >= 12 and data[:4] in [b'\x00\x01\x00\x00', b'OTTO', b'true'], '字体不是可读取的OTF/TTF')
    count = struct.unpack_from('>H', data, 4)[0]
    ensure(12 + count*16 <= len(data), '字体目录损坏')
    table = None
    for i in range(count):
        tag, _, offset, length = struct.unpack_from('>4sIII', data, 12+i*16)
        if tag == b'name':
            ensure(offset+length <= len(data), '字体name表越界')
            table = data[offset:offset+length]
            break
    ensure(table is not None and len(table) >= 6, '字体缺name表')
    _, rows, strings = struct.unpack_from('>HHH', table, 0)
    ensure(6+rows*12 <= len(table) and strings <= len(table), '字体名称记录损坏')
    names = set()
    for i in range(rows):
        platform, encoding, _, name_id, length, offset = struct.unpack_from('>HHHHHH', table, 6+i*12)
        if name_id not in [1, 16]:
            continue
        ensure(strings+offset+length <= len(table), '字体名称字符串越界')
        raw = table[strings+offset:strings+offset+length]
        codec = 'utf-16-be' if platform in [0, 3] else 'mac_roman' if platform == 1 else 'ascii'
        try:
            names.add(raw.decode(codec))
        except UnicodeError:
            continue
    ensure(bool(names), '字体没有可识别的家族名称')
    return sorted(names)


def check_typography(layout, paths):
    defaults = json.loads((Path(__file__).resolve().parent.parent/'templates/poster-typography.json').read_text(encoding='utf-8'))
    t = layout.get('typography')
    ensure(isinstance(t, dict) and t.get('style_id') == defaults['id'], '海报缺电影文字样式配置')
    ensure(t.get('backing_enabled') is False, '电影海报默认不允许文字底板')
    found = {}
    for role in ['title', 'tagline']:
        part = t.get(role)
        ensure(isinstance(part, dict), '缺海报文字角色配置：'+role)
        key = part.get('font_artifact')
        ensure(isinstance(key, str) and key in layout['font_artifacts'] and key in paths, '文字未绑定已登记字体：'+role)
        size = part.get('font_size_px')
        ensure(type(size) in [int, float] and 0 < size < float('inf'), '文字字号无效：'+role)
        ensure(part.get('synthetic_bold') is False and type(part.get('shadow_enabled')) is bool, '文字粗体/投影配置无效：'+role)
        color = part.get('color')
        ensure(isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color), '文字色值无效：'+role)
        names = font_names(paths[key])
        normalized = [re.sub(r'[^a-z0-9\u4e00-\u9fff]', '', n.lower()) for n in names]
        ensure(any(n.startswith(prefix) for n in normalized for prefix in defaults[role]['name_prefixes']),
               '实际字体不是指定阿里字体：'+role)
        found[role] = names
    ensure(t['tagline'].get('uniform_size') is True, 'Tagline须统一字号')
    fixed_size = defaults['tagline']['fixed_base_font_size_px'] * layout['width'] / defaults['base_width']
    ensure(abs(t['tagline']['font_size_px'] - fixed_size) < 1e-6, 'Tagline须使用统一基准字号')
    ensure(t['tagline']['color'].upper() in defaults['tagline']['allowed_colors'], 'Tagline仅使用黑/近黑或白色')
    ensure(t['tagline']['shadow_enabled'] is False, 'Tagline默认不加投影')
    return found
