# Infection Watch

질병관리청(KDCA)의 전국 감염병 표본감시 주간 통계를 보여주는 비공식 독립형 현황판입니다.

**공개 사이트:** https://dy0000000.github.io/infection-watch/

## 언어와 공유

| 언어 | 바로가기 |
| --- | --- |
| 한국어 · 기본값 | https://dy0000000.github.io/infection-watch/?lang=ko |
| English | https://dy0000000.github.io/infection-watch/?lang=en |
| 日本語 | https://dy0000000.github.io/infection-watch/?lang=ja |
| 简体中文 | https://dy0000000.github.io/infection-watch/?lang=zh-CN |

상단 언어 선택기로 화면 문구, 질환명, 분류, 단위, 날짜, 차트, 접근성 설명, 상태 메시지, CSV를 함께 바꿉니다. 인쇄물에도 선택한 언어가 적용됩니다. 모든 언어는 동일한 숫자와 공식 출처 링크를 사용합니다. 화면 번역은 질병관리청의 공식 번역이 아니며, 한국어 원자료를 기준으로 합니다.

- 언어 우선순위: URL의 `lang` → 이 브라우저에 저장한 언어 → 한국어.
- 지원하지 않는 `lang`을 명시하면 한국어로 표시합니다. 브라우저 저장소가 차단되어도 전환과 공유는 작동합니다.
- 공유 버튼은 선택한 언어와 보고서 주차를 URL에 담습니다. 예: `?lang=en&week=2026-47`.
- 언어 전환 시 선택한 주차·분류·검색어를 유지합니다. 검색은 네 언어의 질환명과 지표 ID를 지원합니다.
- CSV는 선택한 언어의 제목·질환명·단위를 쓰며, 숫자와 출처는 변환하지 않습니다. UTF-8 BOM을 포함하고 파일명에 언어를 표시합니다.

## 자료와 자동 갱신

수집 대상은 [질병관리청 표본감시 주간소식지](https://dportal.kdca.go.kr/pot/bbs/BD_selectBbsList.do?q_bbsSn=1010&q_clsfNo=2&q_currPage=1&q_searchVal=%ED%91%9C%EB%B3%B8%EA%B0%90%EC%8B%9C)의 공개 HTML 요약입니다. 각 수치의 원본 링크는 현황판에서 확인할 수 있습니다.

GitHub Actions는 한국 표준시(KST, UTC+9) 기준 수~금 12:17·18:17·22:17, 나머지 요일 18:17에 확인하도록 설정되어 있습니다. 이는 사이트의 확인 일정이며, 공식 발표 시각을 보장하는 것은 아닙니다. `Actions → Refresh KDCA data and publish → Run workflow`로 수동 실행할 수도 있습니다.

수집 성공 시 저장 자료와 화면을 갱신합니다. 연결·파싱 실패 시 기존 자료를 보존하고 화면에 수집 실패 상태를 표시합니다. 사이트 배포 성공과 자료 수집 성공은 별개입니다. `site/data.json`의 `status`, `last_checked`, `last_success` 및 Actions 로그로 확인할 수 있습니다. `last_checked`는 확인을 시도한 시각으로, 수집 성공 시각이 아닙니다.

‘미확인’은 0이 아닙니다. `≈`는 공식 합계와 구성비로 계산한 근삿값입니다. 입원환자 수, 신고환자 수, 외래환자 1,000명당 의심환자, 검출률은 서로 다른 지표입니다. 검출률은 국민 전체의 감염률이 아닙니다. 지역별 집계, 모든 병원체, 긴급 경보는 현재 자동 수집 범위에 포함되지 않습니다.

## 실행과 수정

Python 3.12를 기준으로 구성했습니다.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/update.py --render-only
python -m http.server 8000 --directory site
```

`http://localhost:8000/?lang=en` 등으로 확인합니다. 실제 수집과 렌더링을 함께 실행하려면 `python scripts/update.py`를 사용합니다.

| 파일 | 역할 |
| --- | --- |
| `site/template.html` | HTML·CSS 및 번역 키 |
| `site/app.js` | 언어 선택, 표·차트, 공유·CSV·인쇄 |
| `site/locales/ko.json`, `en.json`, `ja.json`, `zh-CN.json` | 언어별 문구와 지표명 |
| `site/data.json` | 언어와 독립적인 통계·출처·수집 상태 |
| `scripts/update.py` | 공식 자료 수집 및 독립형 HTML 생성 |
| `site/index.html` | 생성된 공개 화면; 직접 수정하지 않음 |
| `tests/test_update.py`, `tests/test_i18n.py` | 수집 검증, 번역 누락·보간 변수·렌더링 무결성 검증 |
| `.github/workflows/publish.yml` | 정기 확인 및 GitHub Pages 배포 |

번역을 수정할 때 네 JSON 파일의 키와 `{year}`, `{week}` 등의 보간 변수를 일치시켜야 합니다. 테스트가 누락과 불일치를 검사합니다. 원자료의 한국어 `group` 값과 지표 ID는 내부 식별자이므로 번역하지 않습니다.

렌더링은 통계·네 언어 번역·JavaScript를 `site/index.html`에 모두 내장합니다. 공개 페이지는 외부 번역 API나 JavaScript CDN을 호출하지 않으며, HTML 파일을 내려받아 열어도 동작합니다. 로컬 파일에서 공개 링크를 공유하려면 웹에 배포한 주소가 필요합니다.

## 배포와 복구

Pages의 Source는 **GitHub Actions**를 사용합니다. `main`의 소스·번역·테스트·워크플로 변경은 검증 후 `index.html`과 `data.json`을 배포합니다. 번역 파일만 수정해도 동일한 배포 과정이 실행되므로 정기 자료 갱신 후에도 다국어 기능이 유지됩니다.

문제 발생 시 해당 변경 커밋을 되돌린 뒤 같은 워크플로를 실행합니다. 통계 저장 파일을 임의의 값으로 덮어쓰거나 수집 실패 상태를 성공으로 바꾸지 않습니다.
