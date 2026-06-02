import configparser
import os

from .paths import CONFIG_PATH


def load_accounts(config_path: str = CONFIG_PATH) -> list[dict[str, str]]:
    cfg = configparser.ConfigParser()
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"未找到配置文件: {config_path}")

    cfg.read(config_path, encoding="utf-8-sig")

    accounts = []
    for section_name in cfg.sections():
        if not section_name.startswith("account:"):
            continue

        account_name = section_name.split(":", 1)[1].strip()
        if not account_name:
            raise ValueError(f"账号节名称无效: [{section_name}]")

        account_token = cfg.get(section_name, "account_token", fallback="").strip()
        if not account_token:
            raise ValueError(f"账号节 [{section_name}] 中缺少 account_token")

        accounts.append({
            "section": section_name,
            "name": account_name,
            "account_token": account_token,
        })

    if not accounts:
        raise ValueError("配置文件中缺少账号配置，请至少添加一个 [account:<name>] 节")

    return accounts


def load_scheduler_config(config_path: str = CONFIG_PATH) -> tuple[str, str]:
    cfg = configparser.ConfigParser()
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"未找到配置文件: {config_path}")

    cfg.read(config_path, encoding="utf-8-sig")
    if "config" not in cfg:
        raise ValueError("配置文件中缺少 [config] 节")

    section = cfg["config"]
    cron_expr = section.get("cron", "").strip()
    if not cron_expr:
        raise ValueError("config.ini 中缺少 cron 配置项")

    tz_name = section.get("timezone", "UTC").strip()
    return cron_expr, tz_name
