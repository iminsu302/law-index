#!/usr/bin/env python3
"""src/template.html 에 data/laws.json, data/meta.json 을 넣어 파일 하나짜리 dist/index.html 을 만든다."""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def inline(obj):
    # <script> 안에 넣으므로 '</' 가 태그를 닫지 않게 막는다
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

def main():
    tpl = open(os.path.join(ROOT, 'src', 'template.html'), encoding='utf-8').read()
    data = json.load(open(os.path.join(ROOT, 'data', 'laws.json'), encoding='utf-8'))
    meta = json.load(open(os.path.join(ROOT, 'data', 'meta.json'), encoding='utf-8'))
    assert tpl.count('__LAWS_DATA__') == 1 and tpl.count('__LAWS_META__') == 1
    html = tpl.replace('__LAWS_META__', inline(meta)).replace('__LAWS_DATA__', inline(data))
    os.makedirs(os.path.join(ROOT, 'dist'), exist_ok=True)
    out = os.path.join(ROOT, 'dist', 'index.html')
    open(out, 'w', encoding='utf-8').write(html)
    print(f'{out}  {len(html.encode()) / 1e6:.2f} MB, {sum(r["t"] == "a" for r in data)}개 조문')

if __name__ == '__main__':
    main()
