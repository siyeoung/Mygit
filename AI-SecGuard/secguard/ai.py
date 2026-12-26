"""Optional local LLM analysis. Only allowlisted rule-derived facts leave the app."""
import http.client
import json
import os
import re

def analyze(report):
    model=os.environ.get("SECGUARD_OLLAMA_MODEL","").strip()
    if not model or not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,100}",model):
        raise ValueError("SECGUARD_OLLAMA_MODEL 환경변수에 설치된 Ollama 모델명을 설정하세요.")
    facts=[{k:f[k] for k in ("id","title","severity","observed","criterion","risk","remedy")} for f in report["findings"] if f["status"]=="fail"]
    if not facts:raise ValueError("분석할 취약 판정이 없습니다.")
    payload={"model":model,"stream":False,"options":{"num_predict":500},
             "prompt":"너는 방어적 Linux 보안 분석 보조 도구다. 아래 점검 엔진의 검출 사실만 근거로 한국어로 설명하라. "
             "위험 우선순위, 영향, 검증 및 조치 전 주의사항을 제안하라. 취약 판정이나 발견되지 않은 사실을 새로 만들지 말고, "
             "명령 실행이나 자동 변경은 하지 말라. 이 결과는 승인된 관리자가 검토한다.\n"+json.dumps(facts,ensure_ascii=False)}
    # Fixed loopback target, no redirects, bounded response, no credentials.
    conn=http.client.HTTPConnection("127.0.0.1",11434,timeout=60)
    try:
        conn.request("POST","/api/generate",json.dumps(payload).encode(),{"Content-Type":"application/json"})
        response=conn.getresponse()
        body=response.read(65537)
        if response.status!=200 or len(body)>65536:raise RuntimeError("Ollama 응답 오류 또는 응답 한도 초과")
        data=json.loads(body)
        content=data.get("response")
        if not isinstance(content,str) or not content.strip():raise RuntimeError("AI 응답이 비어 있습니다.")
        return {"mode":"ollama","model":model,"text":content[:12000],"note":"AI 제안입니다. 판정 및 시스템 설정은 변경하지 않습니다."}
    except (OSError,http.client.HTTPException,ValueError) as exc:
        raise RuntimeError("로컬 Ollama 서버 또는 모델 응답을 확인하세요.") from exc
    finally:conn.close()
