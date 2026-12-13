#!/usr/bin/env python3
"""국가법령정보 Open API에서 현행 법령을 받아 data/laws.json, data/meta.json 을 만든다.

사용법:  LAW_OC=<인증키> python3 scripts/fetch_laws.py [--force]
  - 바뀐 법령이 없으면 아무것도 쓰지 않고 종료 코드 0, 출력 'unchanged'.
  - 바뀐 법령이 있으면 다시 받아 쓰고 출력 'changed: ...'.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
API = 'https://www.law.go.kr/DRF/'

# 색인에 들어가는 법령: id, 정식 명칭 (index.html 의 LAWS 와 id 가 같아야 함)
LAWS = [
    ('sanan',     '산업안전보건법'),
    ('sanan_dec', '산업안전보건법 시행령'),
    ('sanan_reg', '산업안전보건법 시행규칙'),
    ('rule',      '산업안전보건기준에 관한 규칙'),
    ('jung',      '중대재해 처벌 등에 관한 법률'),
    ('jung_dec',  '중대재해 처벌 등에 관한 법률 시행령'),
]


def get_json(path, **params):
    oc = os.environ.get('LAW_OC')
    if not oc:
        sys.exit('LAW_OC 환경변수(법제처 Open API 인증키)가 없습니다.')
    q = urllib.parse.urlencode({'OC': oc, 'type': 'JSON', **params})
    url = f'{API}{path}?{q}'
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                body = r.read().decode('utf-8')
            return json.loads(body)
        except Exception as e:  # 네트워크 오류나 일시적인 HTML 오류 응답
            if attempt == 3:
                raise RuntimeError(f'{path} {params}: {e}') from e
            time.sleep(2 ** attempt * 3)


def find_versions(name, today):
    """시행일 기준(eflaw) 목록에서 오늘 시행 중인 버전과 시행 예정 버전을 고른다.
    (target=law 의 '현행' 본문은 나중에 공포된 개정이 빠져 있을 수 있어 쓰지 않는다)"""
    res = get_json('lawSearch.do', target='eflaw', query=name, display=100)
    items = res.get('LawSearch', {}).get('law', [])
    if isinstance(items, dict):
        items = [items]
    items = [x for x in items if x.get('법령명한글') == name]
    past = [x for x in items if x['시행일자'] <= today]
    if not past:
        raise RuntimeError(f'시행 중인 법령을 찾지 못했습니다: {name}')
    cur = max(past, key=lambda x: (x['시행일자'], x['공포일자'], int(x['법령일련번호'])))
    upcoming = sorted({(x['시행일자'], x['공포일자'], x['공포번호'], x['제개정구분명'])
                       for x in items if x['시행일자'] > today})
    return cur, [{'ef': fmt_date(e), 'prom': fmt_date(p), 'no': int(n), 'kind': k} for e, p, n, k in upcoming]


# ---------- 표기 정리: 기존 색인 표기(“ ”, 2020. 5. 26.)에 맞춤 ----------
DATE_RE = re.compile(r'(\d{4})\.(\d{1,2})\.(\d{1,2})(?!\d)\.?')

def fix_dates_in(m):
    return DATE_RE.sub(lambda d: f'{d[1]}. {int(d[2])}. {int(d[3])}.', m.group(0))

def tidy(s):
    s = re.sub(r'<img[^>]*>|</img>', '', s).strip()
    s = re.sub(r'<[^<>]*>', fix_dates_in, s)
    s = re.sub(r'\[[^\[\]]*\]', fix_dates_in, s)
    s = re.sub(r'"([^"\n]*)"', r'“\1”', s)
    s = re.sub(r'삭제<', '삭제 <', s)
    s = re.sub(r'[ \t\u3000]{2,}', ' ', s)
    return s

def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]

def text_of(v):
    if isinstance(v, list):
        return '\n'.join(text_of(x) for x in v)
    if isinstance(v, dict):
        return v.get('content', '')
    return v or ''


def convert(law_id, body):
    units = as_list(body['법령']['조문']['조문단위'])
    out = []
    for u in units:
        content = text_of(u.get('조문내용')).strip()
        if u.get('조문여부') == '전문':
            if content:
                out.append({'l': law_id, 't': 'h', 'x': tidy(re.sub(r'\s+', ' ', content))})
            continue
        n = int(u['조문번호'])
        s = int(u.get('조문가지번호') or 0)
        no = f'제{n}조' + (f'의{s}' if s else '')
        ti = (u.get('조문제목') or '').strip()
        rest = content
        pre = f'{no}({ti})' if ti else no
        if rest.startswith(pre):
            rest = rest[len(pre):]
        else:
            rest = re.sub(r'^제\d+조(?:의\d+)?(?:\(.*?\))?', '', rest, count=1)
        lines = []
        if rest.strip():
            lines.append(tidy(rest))
        for hang in as_list(u.get('항')):
            if hang.get('항내용'):
                lines.extend(tidy(x) for x in text_of(hang['항내용']).split('\n') if x.strip())
            for ho in as_list(hang.get('호')):
                if ho.get('호내용'):
                    lines.extend(tidy(x) for x in text_of(ho['호내용']).split('\n') if x.strip())
                for mok in as_list(ho.get('목')):
                    if mok.get('목내용'):
                        lines.extend(tidy(x) for x in text_of(mok['목내용']).split('\n') if x.strip())
        ref = text_of(u.get('조문참고자료')).strip()
        if ref:
            ref = re.sub(r'(?<=[가-힣)])(\d+\. )', r'\n\1', ref)
            ref = ref.replace('][', ']\n[')  # [시행일] 안의 붙어 있는 호 번호 분리
            lines.extend(tidy(x) for x in ref.split('\n') if x.strip())
        lines = [x for x in lines if x.strip()]
        out.append({'l': law_id, 't': 'a', 'n': n, 's': s, 'no': no, 'ti': ti, 'x': '\n'.join(lines)})
    return out


def fmt_date(ymd):
    return f'{ymd[:4]}. {int(ymd[4:6])}. {int(ymd[6:8])}.'


def main():
    force = '--force' in sys.argv
    os.makedirs(DATA, exist_ok=True)
    meta_path = os.path.join(DATA, 'meta.json')
    old = json.load(open(meta_path, encoding='utf-8')) if os.path.exists(meta_path) else {'laws': {}}

    today = date.today().strftime('%Y%m%d')
    found = {lid: find_versions(name, today) for lid, name in LAWS}
    changed = [lid for lid, (h, up) in found.items()
               if force or old['laws'].get(lid, {}).get('ver') != f"{h['법령일련번호']}@{h['시행일자']}"
               or old['laws'].get(lid, {}).get('upcoming') != up]
    if not changed:
        print('unchanged')
        return

    records, meta = [], {'fetched': date.today().isoformat(), 'laws': {}}
    for lid, name in LAWS:
        h, upcoming = found[lid]
        body = get_json('lawService.do', target='eflaw', MST=h['법령일련번호'], efYd=h['시행일자'])
        recs = convert(lid, body)
        if sum(r['t'] == 'a' for r in recs) < 5:
            raise RuntimeError(f'{name}: 조문이 너무 적습니다. 응답을 확인하세요.')
        records += recs
        meta['laws'][lid] = {
            'name': name, 'ver': f"{h['법령일련번호']}@{h['시행일자']}", 'upcoming': upcoming,
            'ef': fmt_date(h['시행일자']),
            'anc': f"{h['법령구분명']} 제{int(h['공포번호'])}호, {fmt_date(h['공포일자'])}, {h['제개정구분명']}",
        }
        time.sleep(0.5)
    with open(os.path.join(DATA, 'laws.json'), 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, separators=(',', ':'))
    with open(meta_path, 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print('changed: ' + ', '.join(meta['laws'][c]['name'] for c in changed))


if __name__ == '__main__':
    main()
