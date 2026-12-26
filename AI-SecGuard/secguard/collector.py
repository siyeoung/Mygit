"""Read-only Linux collector. Never reads shadow contents or transmits evidence."""
import argparse
import json
import os
import platform
import stat
import subprocess
from pathlib import Path

def meta(path):
    try:
        s=os.lstat(path)
        return {"mode":stat.S_IMODE(s.st_mode),"uid":s.st_uid,"regular":stat.S_ISREG(s.st_mode)}
    except OSError:
        return None

def bounded_text(path):
    try:
        with open(path,encoding="utf-8",errors="strict") as f:
            data=f.read(1024*1024+1)
        return data if len(data)<=1024*1024 else None
    except (OSError,UnicodeError):
        return None

def collect():
    if platform.system()!="Linux":
        raise RuntimeError("Linux 환경에서만 수집 가능합니다. macOS라면 Linux VM/컨테이너를 사용하세요.")
    e={"schema_version":1,"origin":"linux_collector"}
    passwd=bounded_text("/etc/passwd")
    if passwd is not None:
        try:
            count=0
            for line in passwd.splitlines():
                if not line.strip() or line.startswith("#"):continue
                cols=line.split(":")
                if len(cols)!=7:raise ValueError()
                count+=int(cols[2])==0
            e["uid0_count"]=count
        except ValueError:pass
    for key,path in [("passwd_mode","/etc/passwd"),("shadow_mode","/etc/shadow"),("sshd_config_mode","/etc/ssh/sshd_config")]:
        e[key]=meta(path)
    login=bounded_text("/etc/login.defs")
    if login is not None:
        for key,config in [("pass_max_days","PASS_MAX_DAYS"),("pass_warn_age","PASS_WARN_AGE")]:
            values=[line.split("#",1)[0].split()[1:] for line in login.splitlines()
                    if line.split("#",1)[0].split()[:1]==[config]]
            if len(values)==1 and len(values[0])==1:
                try:
                    n=int(values[0][0])
                    if -1<=n<=10000000:e[key]=n
                except ValueError:pass
    # Effective global/default values only. Match-specific contexts are not evaluated.
    # No shell, no dynamic command arguments, no auto-remediation.
    for executable in ("/usr/sbin/sshd","/sbin/sshd"):
        if not Path(executable).is_file():continue
        try:
            result=subprocess.run([executable,"-T"],capture_output=True,text=True,timeout=6,
                                  env={"PATH":"/usr/sbin:/usr/bin:/sbin:/bin","LANG":"C"})
            if result.returncode==0:
                fields=dict(line.split(None,1) for line in result.stdout.splitlines() if len(line.split(None,1))==2)
                for key,src,allowed in [
                    ("ssh_root_login","permitrootlogin",{"yes","no","prohibit-password","without-password","forced-commands-only"}),
                    ("ssh_password_auth","passwordauthentication",{"yes","no"}),
                    ("ssh_empty_passwords","permitemptypasswords",{"yes","no"})]:
                    if fields.get(src) in allowed:e[key]=fields[src]
                try:
                    n=int(fields.get("maxauthtries",""))
                    if 1<=n<=100000:e["ssh_max_auth_tries"]=n
                except ValueError:pass
        except (OSError,subprocess.SubprocessError,UnicodeError):pass
        break
    return e

def main():
    parser=argparse.ArgumentParser(description="AI-SecGuard authorized Linux read-only evidence collector")
    parser.add_argument("--out",default="evidence.json")
    args=parser.parse_args()
    try:
        result=collect()
        # Exclusive create avoids overwriting an existing file.
        fd=os.open(args.out,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
        print("수집 완료:",args.out,"(누락 값은 미확인 처리)")
    except (OSError,RuntimeError) as exc:parser.exit(1,f"수집 실패: {exc}\n")
if __name__=="__main__":main()
