"""Deterministic, illustrative Linux baseline. Not a compliance certification."""
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    title: str
    severity: str
    field: str
    criterion: str
    risk: str
    remedy: str
    predicate: Callable

# Risk levels and thresholds are prototype policy choices, not CVSS scores.
RULES = [
    Rule("SSH-01","SSH","Root 직접 로그인","High","ssh_root_login","PermitRootLogin = no",
        "직접 관리자 로그인을 허용하면 관리자 계정에 대한 인증 공격의 영향을 줄이기 어렵습니다.",
        "대체 관리자 계정과 콘솔 접속을 확보한 뒤 PermitRootLogin no를 검토하고 sshd 설정을 검증·재점검하세요.", lambda v:v=="no"),
    Rule("SSH-02","SSH","SSH 비밀번호 인증","Medium","ssh_password_auth","PasswordAuthentication = no",
        "비밀번호 인증은 추측 및 재사용된 자격증명에 노출될 수 있습니다.",
        "키 기반 인증과 복구 경로가 준비된 환경에서 비밀번호 인증 제한을 검토하세요. 다른 인증 방식도 별도로 확인해야 합니다.", lambda v:v=="no"),
    Rule("SSH-03","SSH","빈 비밀번호 인증","High","ssh_empty_passwords","PermitEmptyPasswords = no",
        "빈 비밀번호 허용은 잘못 구성된 계정의 접근 위험을 높입니다.",
        "PermitEmptyPasswords no를 검토하고 실제 인증 정책을 별도로 확인하세요.",lambda v:v=="no"),
    Rule("SSH-04","SSH","인증 시도 제한","Medium","ssh_max_auth_tries","MaxAuthTries ≤ 4",
        "접속당 인증 시도가 많으면 반복 인증 시도에 대한 방어가 약해질 수 있습니다.",
        "접속당 인증 시도 수를 4 이하로 제한하는 정책을 검토하고 정상 사용자의 접속을 확인하세요.",lambda v:1<=v<=4),
    Rule("ACC-01","계정","UID 0 계정 중복","High","uid0_count","로컬 /etc/passwd의 UID 0 계정 수 = 1",
        "추가 UID 0 계정은 최고 권한 계정의 관리 및 추적을 어렵게 만듭니다.",
        "추가 UID 0 계정이 정상적으로 승인된 계정인지 검토하고 업무 영향 확인 후 관리 절차에 따라 조치하세요.",lambda v:v==1),
    Rule("FIM-01","파일 권한","passwd 파일 권한","High","passwd_mode","root 소유, 일반 파일, 그룹·기타 쓰기 금지",
        "비인가 쓰기 권한은 계정 정보의 무결성을 위협할 수 있습니다.",
        "배포판 기준과 소유권을 확인하고 그룹·기타 쓰기 권한을 제거하도록 변경을 검토하세요.",lambda v:v["regular"] and v["uid"]==0 and v["mode"]&0o022==0),
    Rule("FIM-02","파일 권한","shadow 파일 권한","High","shadow_mode","root 소유, 일반 파일, 기타 권한·그룹 쓰기/실행 금지",
        "암호 해시 파일에 대한 부적절한 권한은 민감한 인증 정보를 노출하거나 변조할 위험을 높입니다.",
        "배포판의 shadow 그룹 정책을 확인 후 일반 사용자 접근을 제한하세요. 파일 내용은 수집하지 않습니다.",lambda v:v["regular"] and v["uid"]==0 and v["mode"]&0o037==0),
    Rule("FIM-03","파일 권한","SSH 설정 파일 권한","Medium","sshd_config_mode","root 소유, 일반 파일, 그룹·기타 쓰기 금지",
        "인증 설정 파일을 일반 사용자가 변경할 수 있으면 접근통제 설정이 변조될 수 있습니다.",
        "SSH 설정 파일의 소유자와 쓰기 권한을 확인하세요. Include 파일 권한은 별도 점검이 필요합니다.",lambda v:v["regular"] and v["uid"]==0 and v["mode"]&0o022==0),
    Rule("POL-01","정책","기본 비밀번호 최대 사용 기간","Low","pass_max_days","1~90일 (예시 조직 정책)",
        "예시 조직 정책을 벗어난 기본 비밀번호 사용 기간입니다. 주기적 변경이 모든 환경에서 권장되는 것은 아닙니다.",
        "조직의 인증 정책과 배포판 설정을 확인하세요. login.defs는 일반적으로 신규 계정 기본값이며 기존 계정은 별도 확인이 필요합니다.",lambda v:1<=v<=90),
    Rule("POL-02","정책","비밀번호 만료 사전 경고","Low","pass_warn_age","7일 이상 (예시 조직 정책)",
        "만료 경고 기간이 짧으면 사용자 업무에 영향을 줄 수 있습니다.",
        "비밀번호 만료 정책을 사용하는 조직이라면 사전 경고 기간을 검토하세요.",lambda v:v>=7),
]
WEIGHTS={"High":5,"Medium":3,"Low":1}
def evaluate(evidence:dict)->dict:
    rows=[]
    for r in RULES:
        value=evidence.get(r.field)
        if value is None:
            status="unknown"
            observed="수집 불가 / 미적용 여부 확인 필요"
        else:
            status="pass" if r.predicate(value) else "fail"
            observed=(f"mode={value['mode']:04o}, uid={value['uid']}, 일반파일={value['regular']}"
                      if isinstance(value,dict) else str(value))
        rows.append(dict(id=r.id,category=r.category,title=r.title,severity=r.severity,
                         status=status,observed=observed,criterion=r.criterion,risk=r.risk,remedy=r.remedy))
    tested=[r for r in rows if r["status"]!="unknown"]
    denominator=sum(WEIGHTS[r["severity"]] for r in tested)
    score=round(100*sum(WEIGHTS[r["severity"]] for r in tested if r["status"]=="pass")/denominator) if denominator else None
    return {"score":score,"coverage":round(100*len(tested)/len(rows)),"findings":rows}
