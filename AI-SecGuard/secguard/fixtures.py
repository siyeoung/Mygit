"""Synthetic evidence only. Does not modify a real server."""
def sample(scenario):
    safe=scenario=="hardened"
    return {
        "schema_version":1,
        "origin":"synthetic",
        "ssh_root_login":"no" if safe else "yes",
        "ssh_password_auth":"no" if safe else "yes",
        "ssh_empty_passwords":"no",
        "ssh_max_auth_tries":3 if safe else 6,
        "uid0_count":1 if safe else 2,
        "passwd_mode":{"mode":0o644 if safe else 0o666,"uid":0,"regular":True},
        "shadow_mode":{"mode":0o640,"uid":0,"regular":True},
        "sshd_config_mode":{"mode":0o600,"uid":0,"regular":True},
        "pass_max_days":90 if safe else 99999,
        "pass_warn_age":7,
    }
