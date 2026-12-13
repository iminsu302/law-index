# 안전법령 색인

산업안전보건법·중대재해처벌법과 하위 법령(시행령·시행규칙·안전보건규칙)의 조문 검색 도구.
파일 하나(`dist/index.html`)로 동작하며, 서버 없이 열어도 된다.

- 위반 시 처벌(벌칙·과태료·과징금) 자동 연결
- 현장 용어 동의어 검색 (MSDS, 하청, 특검 등)
- 즐겨찾기·메모 (브라우저에 저장, 내보내기/가져오기)
- 시행 예정 개정 표시

## 구조

| 경로 | 내용 |
|---|---|
| `src/template.html` | 화면과 동작 (데이터 자리표시자 `__LAWS_DATA__`, `__LAWS_META__`) |
| `data/laws.json` | 조문 데이터 |
| `data/meta.json` | 법령별 시행일·공포번호·시행 예정 개정 |
| `scripts/fetch_laws.py` | 법제처 Open API(시행일 기준 `eflaw`)에서 데이터 갱신 |
| `scripts/build.py` | 템플릿 + 데이터 → `dist/index.html` |

## 직접 실행

```bash
export LAW_OC=<법제처 Open API 인증키>
python3 scripts/fetch_laws.py     # 바뀐 게 없으면 'unchanged'
python3 scripts/build.py          # dist/index.html 생성
```

## 자동 업데이트 (GitHub Actions)

`.github/workflows/update.yml` 이 매주 월요일 법령 변경을 확인하고, 바뀌었으면 `data/` 를 커밋한 뒤
GitHub Pages 로 배포한다. 필요한 설정:

1. 저장소 Settings → Secrets and variables → Actions → `LAW_OC` 에 인증키 등록
2. Settings → Pages → Source 를 **GitHub Actions** 로 선택
3. Actions 탭에서 "법령 업데이트 및 배포"를 한 번 수동 실행

실행이 실패하면 GitHub가 저장소 주인에게 메일로 알린다.
