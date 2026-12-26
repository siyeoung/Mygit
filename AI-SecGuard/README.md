# AI-SecGuard

내부 Linux 인프라의 설정 상태를 읽기 전용으로 수집하고, 규칙 기반으로 자동 판정한 후 웹 대시보드에서 위험도·증거·조치 방법·점검 이력을 확인하는 **로컬 실행용 보안점검 프로토타입**입니다.

선택 기능으로 로컬 Ollama 모델에 이미 판정된 취약 정보를 전달해 관리자가 검토할 분석 의견을 생성합니다. AI와 점검 판정은 분리되어 있으며 도구는 시스템 설정을 수정하지 않습니다.

> v0.1.0 · 공식 인증·컴플라이언스 진단 제품이 아닙니다. 시연 결과는 가상 데이터입니다. 실제 수집은 직접 소유하거나 명시적인 점검 허가를 받은 Linux 환경으로 제한하세요.

## 1. 빠른 실행 (MacBook M2 / Python)

터미널을 열고 압축 해제한 AI-SecGuard 폴더로 이동합니다. Finder에서 폴더를 터미널에 끌어 놓아 경로를 입력할 수 있습니다.

~~~bash
cd ~/Downloads/AI-SecGuard
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
~~~

- 폴더 위치가 다르면 첫 줄의 경로를 바꾸세요.
- Python 3.12 이상 사용을 권장합니다. 제작 환경은 Python 3.12.16입니다.
- 브라우저에서 **http://127.0.0.1:8000** 에 접속합니다.
- 처음 실행하면 시연 자산 WEB-01, DB-01과 가상의 점검 결과 두 건을 자동 생성합니다.
- 서버 종료: 터미널에서 Control+C. 다음 실행에는 가상환경 활성화(source .venv/bin/activate) 및 python run.py만 필요합니다.
- 인터넷은 최초 패키지 설치에 필요할 수 있습니다. 대시보드 자체는 외부 CDN에 의존하지 않습니다.
- 8000 포트 충돌 시 python -m uvicorn secguard.app:app --host 127.0.0.1 --port 8001 --no-proxy-headers 실행 후 주소를 바꿉니다.

## 2. 가장 먼저 해볼 시연

1. 대시보드에서 WEB-01의 취약 시나리오(6건, 39점)와 DB-01의 강화 시나리오(0건, 100점)를 확인합니다. 처음 두 자산의 최신 점검 범위는 각각 100%입니다.
2. 취약점 관리에서 SSH-01을 찾아 상세 증거, 판정 기준, 대응 방안을 읽습니다.
3. SSH-01의 조치 상태를 '조치 중' 또는 '조치 완료(관리자 표시)'로 변경합니다. 점수는 바뀌지 않습니다. **상태 변경은 실제 보안조치가 아닙니다.**
4. 자산 관리 → WEB-01 점검 실행 → 강화 설정 시나리오를 선택합니다.
5. 점검 이력에서 기존 39점과 새로운 100점을 비교합니다. 이 변화는 합성 데이터에 의한 시연이며 실제 시스템의 개선 결과가 아닙니다.
6. 상세 결과에서 보고서 인쇄 / PDF를 눌러 브라우저 인쇄 메뉴의 PDF 저장 기능을 이용합니다.

## 3. 실제 수집 모드

### 3-1. Linux VM 또는 승인된 Linux 대상

수집기 secguard/collector.py만 대상 환경에 복사하거나 프로젝트를 복사한 다음 Python으로 실행합니다.

~~~bash
python3 secguard/collector.py --out evidence.json
~~~

수집기는 Linux에서만 실행됩니다. 별도 Python 라이브러리가 필요하지 않습니다. 관리자 권한이 없거나 SSH 설정을 조회할 수 없는 경우 해당 값을 미수집으로 남깁니다. 점검 대상 서버의 운영 정책에 따라 승인된 권한으로 실행하세요. 중복 파일명이 있으면 덮어쓰지 않고 종료합니다.

수집한 JSON 파일을 안전하게 Mac으로 옮깁니다. 대시보드에서 데이터 범위 → 실제 수집 → 자산 관리 → 자산 등록 → JSON 반입 → 파일 선택 순서로 실행합니다.

서버 주소는 자산에 표시하기 위한 메타데이터이며 원격 접속용이 아닙니다. 수집기는 네트워크 통신, 비밀번호·암호 해시 수집, 자동 설정 변경을 하지 않습니다. /etc/shadow의 내용은 열지 않고 파일 메타데이터만 읽습니다. /etc/passwd에서 UID 0 계정의 이름이 아닌 개수만 산출합니다.

### 3-2. Mac에서 Docker로 실제 수집 형식 실습 (선택)

Docker를 별도로 설치하고 실행한 상태에서 프로젝트 루트에서 다음을 실행합니다. 이미지 다운로드에는 네트워크가 필요합니다.

~~~bash
mkdir -p collector-output
docker build -f Dockerfile.collector -t secguard-collector .
docker run --rm --network none --read-only \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/collector-output:/out" \
  secguard-collector --out /out/evidence.json
~~~

collector-output/evidence.json을 실제 수집 모드에서 반입합니다. 이는 **격리된 컨테이너 자체**의 상태이지 Mac 호스트나 운영 서버의 상태가 아닙니다. SSH 서버가 설치되지 않은 컨테이너라면 SSH 점검이 미확인일 수 있습니다. Docker 실행은 제작 환경에서 확인하지 못했습니다. Linux VM에서는 위의 직접 수집 방법을 이용해도 됩니다.

### 3-3. 수집 신뢰 경계

schema_version: 1, origin: "linux_collector"와 허용된 타입 및 필드만 받습니다. examples/의 합성 JSON에는 origin: "synthetic"이 있으며 실제 수집 API는 이를 거부합니다. 다만 해당 표시는 파일 위조를 방지하는 디지털 서명이 아니므로 실제 출처, 자산과의 대응 및 최신성은 관리자가 확인해야 합니다. 파일 누락 또는 미수집 필드(null)는 미확인입니다.

## 4. 선택 기능: 실제 로컬 AI 연동

기본 버전은 AI 없이 동작합니다. Ollama와 로컬 모델을 별도로 준비하세요. 사용자의 MacBook 메모리에 맞는 모델을 선택합니다.

1. Ollama가 Mac에서 실행 중인지 확인합니다.
2. 터미널에서 ollama list로 설치된 모델명을 확인합니다.
3. 기존 AI-SecGuard 서버를 Control+C로 종료하고 다음을 입력합니다. 모델명은 실제 목록에 나온 이름으로 바꿉니다.

~~~bash
source .venv/bin/activate
export SECGUARD_OLLAMA_MODEL="실제_설치한_모델명"
python run.py
~~~

4. 브라우저를 다시 열고 취약 판정이 있는 점검 상세 화면에서 '로컬 AI 분석 요청'을 선택합니다.

AI 처리 경로: 판정된 취약 항목의 규칙 ID·위험도·정형화된 증거·기준·권고 문구 → 로컬 Ollama (127.0.0.1:11434) → 검토용 의견. 자산명, IP, 계정명, 인증정보, 임의 파일 내용은 전송하지 않습니다. AI 결과는 점수/판정을 바꾸지 않으며 실행 명령이나 원격 설정 변경으로 이어지지 않습니다. AI 결과는 화면 표시만 하며 DB에 저장하지 않습니다. 제작 환경에서는 실제 Ollama 모델 실행은 확인하지 못했지만 모의 HTTP 응답으로 요청 형식과 민감정보 제외를 테스트했습니다.

## 5. 시스템 구조

~~~
[승인된 Linux]                   [시연 시나리오]
  collector.py                        fixtures.py
      | (정형 JSON 반입)                    |
      +---------------+------------------+
                      v
               FastAPI REST API
                      |
               Pydantic 입력 검증
                      |
             규칙 엔진 (10개 점검)
               /               \
        SQLite 점검/이력     선택적 로컬 AI
               |               |
               +-------+-------+
                       v
         HTML/CSS/JS 보안 대시보드
~~~

- Python: Linux 수집기, 정책 평가, API.
- FastAPI + Uvicorn: REST 서버 및 JSON 스키마.
- SQLite: 자산, 점검 실행, 규칙별 진단 결과 및 조치 상태.
- HTML/CSS/JavaScript: 반응형 화면, 통계 차트와 결과표 (외부 JS/CSS 미사용).
- Docker: 선택적 Linux 수집 테스트 환경.
- Ollama: 선택적인 로컬 LLM 분석 보조.

데이터 파일은 data/secguard.db에 생성됩니다. 초기 데이터는 신규 DB에 한 번만 추가합니다. 자산 삭제는 해당 자산의 점검·취약점 이력을 함께 삭제합니다. 중요한 작업은 미리 DB를 백업하세요.

## 6. 10개 점검 정책

| ID | 항목 | 기준(자체 예시) | 위험도 |
|---|---|---|---|
| SSH-01 | Root 직접 로그인 | no | High |
| SSH-02 | SSH 비밀번호 인증 | no | Medium |
| SSH-03 | 빈 비밀번호 인증 | no | High |
| SSH-04 | SSH 인증 시도 한도 | 1~4회/연결 | Medium |
| ACC-01 | 로컬 UID 0 계정 | 1개 | High |
| FIM-01 | passwd 권한 | root, 일반파일, 그룹/기타 쓰기 금지 | High |
| FIM-02 | shadow 권한 | root, 일반파일, 기타 권한 및 그룹 쓰기/실행 금지 | High |
| FIM-03 | sshd_config 권한 | root, 일반파일, 그룹/기타 쓰기 금지 | Medium |
| POL-01 | 로그인 기본 최대 사용 기간 | 1~90일 (예시 조직 정책) | Low |
| POL-02 | 로그인 기본 만료 경고 | 7일 이상 (예시 조직 정책) | Low |

위 기준은 직접 정의한 데모 정책입니다. 특정 KISA/CIS 조항을 검증·적용한 공식 점검표가 아닙니다. 조직별 정책 및 배포판 기준을 검토한 후 실제 환경에 맞게 수정해야 합니다.
SSH 전역 기본 설정은 sshd -T에서 읽고 특수 Match 조건은 점검하지 않습니다. SSH 비밀번호 인증을 꺼도 다른 인증 경로가 존재할 수 있습니다. NSS/LDAP, 기존 계정의 패스워드 기간, 배포판별 shadow 그룹 소유권, Include 설정 파일 권한, ACL/SELinux, 서비스 실제 활성화 여부는 별도 점검이 필요합니다.

점수 = round(100 × 양호 항목의 가중치 합 / 판정 가능한 항목의 가중치 합)
- High 5, Medium 3, Low 1 (자체 가중치)
- 판정이 불가능한 항목은 분모에서 제외하고 범위(coverage)로 별도 표시
- 모든 항목이 미확인이면 점수 없음
- 점검 범위 = round(100 × 판정 가능한 항목 수 / 전체 규칙 수)
- 대시보드 평균은 최신 점수가 산출된 자산들의 단순 평균입니다.
- 점수는 CVSS 또는 보안 인증 수치가 아니며 미확인 비율과 함께 해석해야 합니다.

## 7. 코드 수정 순서

| 파일 | 이해할 내용 |
|---|---|
| secguard/fixtures.py | 가상 취약/양호 상태 정의 |
| secguard/rules.py | Rule 자료구조, 조건 비교, 미확인, 위험도, 점수 |
| secguard/collector.py | Linux 설정/파일 메타데이터 수집 |
| secguard/schema.py | 입력값 검증 및 허용 필드 제한 |
| secguard/db.py | 테이블 생성, 결과 저장, 최신 이력 조회 |
| secguard/app.py | REST API, 로컬 접근·요청 제한, 입력/출력 |
| static/index.html, style.css, app.js | 화면 구성, Fetch API, 화면 갱신 |
| secguard/ai.py | 고정 로컬 LLM 엔드포인트, 최소 데이터, 응답 제한 |
| tests/test_secguard.py | 규칙 엔진 및 API 통합 테스트 |

OpenAPI JSON: http://127.0.0.1:8000/openapi.json (외부 CDN 필요 없는 스키마 제공).

## 8. 검증 및 다음 개발

~~~bash
python -m unittest discover -s tests -v
~~~

다음 문서도 함께 참고하세요: docs/DEVELOPMENT_GUIDE.md, docs/TEST_REPORT.md.

보안 제한: 루프백 전용 프로토타입이며 네트워크에 공개하지 마세요. 권한 분리, 실제 사용자 인증/인가, HTTPS, 다중 사용자, 감사 로그, 서명된 수집 증거, 작업 스케줄러, 승인된 원격 에이전트, 정식 보안 가이드 매핑, PostgreSQL, React, CVE/네트워크/Windows 점검은 다음 개발 단계의 후보입니다. AI를 통한 자동 조치는 구현하지 않습니다.
