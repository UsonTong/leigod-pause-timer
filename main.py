import configparser
import json
import os

import requests

CONFIG_FILE = "config/config.ini"                 # 配置文件路径（配合目录挂载）
LEIGOD_BASE = "https://webapi.leigod.com"         # API 地址


def load_accounts(config_path: str = CONFIG_FILE) -> list[dict[str, str]]:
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


class LeigodClient:
    def __init__(self, account_token: str):
        self.session = requests.Session()
        self.base = LEIGOD_BASE
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/88.0.4324.96 Safari/537.36"
            ),
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Connection": "keep-alive",
        }
        self.account_token = account_token.strip()

    def _parse_json_or_waf(self, resp) -> (bool, dict | str):
        text_preview = resp.text[:300]
        lower = text_preview.lower()
        if "<html" in lower and ("cloudwaf" in text_preview or "访问被拦截" in text_preview):
            return False, "请求被目标站点的 WAF/防火墙拦截，请换成本地家庭网络环境运行。"
        try:
            data = json.loads(resp.text)
            return True, data
        except Exception:
            return False, f"响应无法解析为 JSON: {text_preview}"

    def get_account_info(self) -> (bool, dict | str):
        if not self.account_token:
            return False, "配置中的 token 为空"

        url = f"{self.base}/api/user/info"
        body = {
            "account_token": self.account_token,
            "lang": "zh_CN",
            "os_type": 4,
        }

        try:
            resp = self.session.post(url, data=body, headers=self.headers, timeout=10)
        except Exception as e:
            return False, f"获取账号信息请求异常: {e}"

        ok, data_or_msg = self._parse_json_or_waf(resp)
        if not ok:
            return False, f"获取账号信息失败: {data_or_msg}"

        data = data_or_msg
        code = data.get("code")
        if code == 0:
            return True, data.get("data", {})
        if code == 400006:
            return False, "账号未登录或 token 失效"

        return False, f"获取账号信息失败: {data.get('msg', '未知错误')}"

    def is_paused(self) -> (bool, str):
        ok, info = self.get_account_info()
        if not ok:
            return False, info

        pause_status = info.get("pause_status_id")
        if pause_status == 1:
            return True, "当前已暂停"
        if pause_status == 0:
            return True, "当前未暂停"

        return True, f"未知暂停状态: {pause_status}"

    def pause(self) -> str:
        if not self.account_token:
            return "暂停失败: 配置中的 token 为空"

        ok, status_msg = self.is_paused()
        if not ok:
            return f"暂停失败: {status_msg}"
        if "已暂停" in status_msg:
            return "无需操作：账号已经处于暂停状态"

        url = f"{self.base}/api/user/pause"
        body = {
            "account_token": self.account_token,
            "lang": "zh_CN",
            "os_type": 4,
        }

        try:
            resp = self.session.post(url, data=body, headers=self.headers, timeout=10)
        except Exception as e:
            return f"暂停请求异常: {e}"

        ok, data_or_msg = self._parse_json_or_waf(resp)
        if not ok:
            return f"暂停失败: {data_or_msg}"

        data = data_or_msg
        code = data.get("code")
        msg = data.get("msg", "无返回 msg")

        if code == 0:
            return "暂停成功"
        if code == 400006:
            return "暂停失败：token 失效或未登录"

        return f"暂停失败：{msg}（code={code}）"


def run_all_accounts(accounts: list[dict[str, str]]) -> tuple[list[tuple[str, str]], int, int]:
    results = []
    success_count = 0
    failure_count = 0

    for account in accounts:
        label = f"[{account['section']}]"
        client = LeigodClient(account["account_token"])
        result = client.pause()
        results.append((label, result))

        if result.startswith("暂停失败"):
            failure_count += 1
        else:
            success_count += 1

    return results, success_count, failure_count


def main() -> int:
    try:
        accounts = load_accounts(CONFIG_FILE)
    except Exception as e:
        print(f"配置错误: {e}")
        return 1

    results, success_count, failure_count = run_all_accounts(accounts)

    for label, result in results:
        print(f"{label} {result}")

    total_count = len(accounts)
    print(f"汇总：共 {total_count} 个账号，成功 {success_count} 个，失败 {failure_count} 个")
    return 0 if failure_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
