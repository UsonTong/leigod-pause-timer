import requests
import json
import time
from urllib.parse import urlencode
import hashlib
import configparser
import os



CONFIG_FILE = "config.ini"                 # 配置文件名
LEIGOD_BASE = "https://webapi.leigod.com"  # API地址
SIGN_KEY = "5C5A639C20665313622F51E93E3F2783"  # 签名



class LeigodClient:
    def __init__(self, config_path: str = CONFIG_FILE):
        self.config_path = config_path
        self.session = requests.Session()
        self.base = LEIGOD_BASE
        self.sign_key = SIGN_KEY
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

        # 读取 config.ini
        self.uname = ""
        self.password = ""
        self.password_is_md5 = False
        self.account_token = ""
        self._load_config()

    def _load_config(self):
        """
        从 config.ini 读取 uname / password / md5 / account_token。
        """
        cfg = configparser.ConfigParser()
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"未找到配置文件: {self.config_path}")

        cfg.read(self.config_path, encoding="utf-8-sig")
        if "config" not in cfg:
            raise ValueError("配置文件中缺少 [config] 节")

        section = cfg["config"]
        self.uname = section.get("uname", "").strip()
        self.password = section.get("password", "").strip()
        self.account_token = section.get("account_token", "").strip()
        md5_flag = section.get("md5", "0").strip()
        self.password_is_md5 = (md5_flag == "1")

        self._cfg = cfg
        self._cfg_section = section

    def _save_account_token(self, token: str) :
        self.account_token = token
        self._cfg.set("config", "account_token", token)
        with open(self.config_path, "w", encoding="utf-8") as f:
            self._cfg.write(f)

    @staticmethod
    def _md5(text: str) -> str:
        h = hashlib.md5()
        h.update(text.encode("utf-8"))
        return h.hexdigest()

    def _sign_body(self, body: dict) -> None:
        body["ts"] = int(time.time())
        raw = urlencode(sorted(body.items())) + "&key=" + self.sign_key
        body["sign"] = self._md5(raw)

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


    def login(self) -> (bool, str):
        if not self.uname or not self.password:
            return False, "配置文件中用户名或密码为空"

        pwd_to_send = self.password
        if not self.password_is_md5:
            pwd_to_send = self._md5(self.password)

        url = f"{self.base}/api/auth/login/v1"
        body = {
            "account_token": "null",
            "country_code": 86,
            "lang": "zh_CN",
            "mobile_num": self.uname,
            "os_type": 4,
            "password": pwd_to_send,
            "region_code": 1,
            "src_channel": "guanwang",
            "username": self.uname,
        }
        self._sign_body(body)

        try:
            resp = self.session.post(url, data=body, headers=self.headers, timeout=10)
        except Exception as e:
            return False, f"登录请求异常: {e}"

        ok, data_or_msg = self._parse_json_or_waf(resp)
        if not ok:
            return False, f"登录失败：{data_or_msg}"

        data = data_or_msg
        if data.get("code") == 0:
            token = (
                data.get("data", {})
                .get("login_info", {})
                .get("account_token", "")
            )
            if not token:
                return False, "登录成功但未返回 token"
            # 保存 token 到内存和配置文件
            self._save_account_token(token)
            return True, token

        return False, f"登录失败: {data.get('msg', '未知错误')}"

    def get_account_info(self) -> (bool, dict | str):
        if not self.account_token:
            return False, "尚未登录或配置文件中 token 为空"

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
            return False, f"获取账号信息失败：{data_or_msg}"

        data = data_or_msg
        code = data.get("code")
        if code == 0:
            return True, data.get("data", {})
        elif code == 400006:
            return False, "账号未登录或 token 失效"
        else:
            return False, f"获取账号信息失败: {data.get('msg', '未知错误')}"

    def is_paused(self) -> (bool, str):
        ok, info = self.get_account_info()
        if not ok:
            return False, info

        pause_status = info.get("pause_status_id")
        if pause_status == 1:
            return True, "当前已暂停"
        elif pause_status == 0:
            return True, "当前未暂停"
        else:
            return True, f"未知暂停状态: {pause_status}"


    def pause(self) -> str:
        if not self.account_token:
            ok, msg = self.login()
            if not ok:
                return f"暂停失败：{msg}"

        ok, status_msg = self.is_paused()
        if ok and "已暂停" in status_msg:
            return "无需操作：账号已经处于暂停状态"

        url = f"{self.base}/api/user/pause"

        for attempt in range(3):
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
                return f"暂停失败：{data_or_msg}"

            data = data_or_msg
            code = data.get("code")
            msg = data.get("msg", "无返回 msg")

            if code == 0:
                return "暂停成功"

            if code == 400006:
                ok, login_msg = self.login()
                if not ok:
                    return f"暂停失败，token 失效且重新登录失败：{login_msg}"
                continue

            return f"暂停失败：{msg}（code={code}）"

        return "暂停失败：多次重试仍未成功"


def main():
    client = LeigodClient(CONFIG_FILE)
    result = client.pause()
    print(result)


if __name__ == "__main__":
    main()

