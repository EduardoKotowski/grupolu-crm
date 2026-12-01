import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AppConfig:
    secret_key: str
    database_url: str | None
    use_memory: bool
    trusted_hosts: list[str]
    secure_cookie: bool
    bootstrap_email: str
    bootstrap_password: str
    default_lang: str

    @classmethod
    def from_env(cls, overrides: dict | None = None) -> 'AppConfig':
        ov = overrides or {}
        secret = ov.get('SECRET_KEY') or os.getenv('CRM_SECRET', '')
        db_url = ov.get('DATABASE_URL') or os.getenv('LEVELUP_REBUILD_DATABASE_URL') or os.getenv('DATABASE_URL')
        use_memory = bool(ov.get('USE_MEMORY', os.getenv('LEVELUP_USE_MEMORY') == '1' or not db_url))
        hosts_raw = ov.get('TRUSTED_HOSTS')
        if hosts_raw is None:
            render_host = os.getenv('RENDER_EXTERNAL_HOSTNAME', '').strip()
            env_hosts = os.getenv('CRM_HOSTS', 'localhost,127.0.0.1')
            parts = [h.strip() for h in env_hosts.split(',') if h.strip()]
            if render_host and render_host not in parts:
                parts.append(render_host)
            hosts = parts
        else:
            hosts = list(hosts_raw)
        return cls(
            secret_key=secret,
            database_url=db_url,
            use_memory=use_memory,
            trusted_hosts=hosts,
            secure_cookie=bool(ov.get('SESSION_COOKIE_SECURE', os.getenv('CRM_SECURE_COOKIE', '1') == '1')),
            bootstrap_email=os.getenv('CRM_BOOTSTRAP_EMAIL', '').strip().lower(),
            bootstrap_password=os.getenv('CRM_BOOTSTRAP_PASSWORD', ''),
            default_lang=os.getenv('LEVELUP_DEFAULT_LANG', 'pt-BR'),
        )
