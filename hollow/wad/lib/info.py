"""Read the engine's info.c tables (sprites, states, mobj types) so the WAD
builder knows which sprite frames the game code can ask for."""
import os, re, subprocess, json

SRC = os.path.join(os.path.dirname(__file__), '..', '..', 'src')
FIELDS = ['doomednum', 'spawnstate', 'spawnhealth', 'seestate', 'seesound',
          'reactiontime', 'attacksound', 'painstate', 'painchance', 'painsound',
          'meleestate', 'missilestate', 'crashstate', 'deathstate', 'xdeathstate',
          'deathsound', 'speed', 'radius', 'height', 'mass', 'damage',
          'activesound', 'flags', 'flags2']


def _pre():
    src = os.path.abspath(SRC)
    return subprocess.run(['gcc', '-E', '-P', '-DAPPVER_EXEDEF=HEX10B', '-DHOLLOW',
                           '-I' + src, '-I' + os.path.join(src, '..', '..', 'heretic'),
                           os.path.join(src, 'info.c')],
                          check=True, capture_output=True, text=True).stdout


def _block(s, head):
    i = s.index(head)
    j = s.index('};', i)
    return s[i:j]


def load():
    s = _pre()
    sprites = re.findall(r'"(\w{4})"', _block(s, 'char *sprnames[NUMSPRITES] ='))
    # enum names of states, in order
    e = _block(s, 'S_NULL')
    statenames = re.findall(r'\b(S_\w+)', e[:e.index('NUMSTATES')])
    sb = _block(s, 'state_t states[NUMSTATES] =')
    states = []
    for m in re.finditer(r'\{\s*SPR_(\w+)\s*,\s*([^,]+),\s*([^,]+),\s*([^,]+),\s*(\w+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)', sb):
        states.append({'sprite': m.group(1), 'frame': int(m.group(2)) & 0x7fff,
                       'bright': bool(int(m.group(2)) & 0x8000),
                       'next': m.group(5), 'misc1': int(m.group(6)), 'misc2': int(m.group(7))})
    sidx = {n: i for i, n in enumerate(statenames)}
    mb = _block(s, 'mobjinfo_t mobjinfo[NUMMOBJTYPES] =')
    mobjs = []
    for body in re.findall(r'\{([^{}]*)\}', mb):
        vals = [v.strip() for v in body.split(',') if v.strip()]
        if len(vals) < len(FIELDS):
            continue
        mobjs.append(dict(zip(FIELDS, vals)))
    return {'sprites': sprites, 'statenames': statenames, 'states': states,
            'stateindex': sidx, 'mobjs': mobjs}


def sprite_frames(info):
    """sprite name -> sorted set of frame numbers used by any state"""
    out = {n: set() for n in info['sprites']}
    for st in info['states']:
        out.setdefault(st['sprite'], set()).add(st['frame'])
    return out


def sprite_owner(info):
    """sprite name -> (radius, height, flags) of the first mobj type whose
    state chains reach it; sprites reached by no mobj are weapon (psprite)
    sprites."""
    st, idx = info['states'], info['stateindex']
    owner = {}
    for mo in info['mobjs']:
        def num(v):
            v = v.replace('*FRACUNIT', '').replace('FRACUNIT', '1')
            try:
                return int(eval(v.replace('(', '').replace(')', '')))
            except Exception:
                return 0
        r, h = num(mo['radius']), num(mo['height'])
        for f in ('spawnstate', 'seestate', 'painstate', 'meleestate', 'missilestate',
                  'crashstate', 'deathstate', 'xdeathstate'):
            n = mo[f]
            seen = set()
            while n in idx and n != 'S_NULL' and n not in seen:
                seen.add(n)
                k = idx[n]
                if k >= len(st):
                    break
                owner.setdefault(st[k]['sprite'], (r, h, mo['flags']))
                n = st[k]['next']
    return owner


if __name__ == '__main__':
    i = load()
    print(len(i['sprites']), len(i['states']), len(i['statenames']), len(i['mobjs']))
    o = sprite_owner(i)
    print('psprite candidates:', [s for s in i['sprites'] if s not in o])


def psprite_sprites(info):
    """sprites drawn as the player's weapon: reached from the states that
    p_pspr.c names in WeaponInfo (always) or anywhere (if no mobj owns them)"""
    src = open(os.path.join(SRC, 'p_pspr.c')).read()
    i = src.index('weaponinfo_t WeaponInfo')
    j = src.index('};', i)
    st, idx = info['states'], info['stateindex']
    own = sprite_owner(info)

    def walk(names):
        out = set()
        for n in names:
            seen = set()
            while n in idx and n != 'S_NULL' and n not in seen:
                seen.add(n)
                k = idx[n]
                out.add(st[k]['sprite'])
                n = st[k]['next']
        return out
    sure = walk(set(re.findall(r'\b(S_\w+)', src[i:j])))
    maybe = walk(set(re.findall(r'\b(S_\w+)', src))) - set(own)
    return sure | maybe


def death_frames(info):
    """(sprite, frame) -> 0..1 progress through a death sequence"""
    st, idx = info['states'], info['stateindex']
    out = {}
    for mo in info['mobjs']:
        for f in ('deathstate', 'xdeathstate'):
            n = mo[f]
            chain = []
            seen = set()
            while n in idx and n != 'S_NULL' and n not in seen:
                seen.add(n)
                k = idx[n]
                chain.append((st[k]['sprite'], st[k]['frame']))
                n = st[k]['next']
            for i, sf in enumerate(chain):
                out.setdefault(sf, (i + 1) / len(chain))
    return out
