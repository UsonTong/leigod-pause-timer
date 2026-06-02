import os
import sys
import time
import subprocess
from datetime import datetime
import configparser
from croniter import croniter
import pytz

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "config.ini")
SCRIPT_PATH = os.path.join(BASE_DIR, "main.py")
LOGS_DIR = os.path.join(BASE_DIR, "logs")


def ensure_logs_dir():
    if not os.path.exists(LOGS_DIR):
        os.makedirs(LOGS_DIR, exist_ok=True)


def load_config() -> tuple[str, str]:
    cfg = configparser.ConfigParser()
    if not os.path.exists(CONFIG_PATH):
        raise FileNotFoundError(f"未找到配置文件: {CONFIG_PATH}")
    cfg.read(CONFIG_PATH, encoding="utf-8-sig")
    if "config" not in cfg:
        raise ValueError("配置文件中缺少 [config] 节")

    section = cfg["config"]
    cron_expr = section.get("cron", "").strip()
    if not cron_expr:
        raise ValueError("config.ini 中缺少 cron 配置项")

    tz_name = section.get("timezone", "UTC").strip()
    return cron_expr, tz_name


def get_timezone(tz_name: str):
    try:
        return pytz.timezone(tz_name)
    except Exception:
        print(f"[scheduler] 无法识别时区 '{tz_name}'，回退到 UTC")
        return pytz.UTC


def safe_get_mtime(path: str) -> float | None:
    try:
        return os.path.getmtime(path)
    except Exception:
        return None


def run_pause_script(tz):
    now_local = datetime.now(tz)
    now_str = now_local.strftime("%Y-%m-%d %H:%M:%S %Z")
    log_filename = now_local.strftime("%y-%m-%d-%H-%M-%S") + ".log"
    log_filepath = os.path.join(LOGS_DIR, log_filename)

    print(f"[{now_str}] 开始执行多账号暂停脚本: {SCRIPT_PATH}")
    print(f"[{now_str}] 日志保存到: {log_filepath}")

    cmd = [sys.executable, SCRIPT_PATH]

    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        output = (result.stdout or "") + (result.stderr or "")

        if output:
            print(output, end="")

        with open(log_filepath, "w", encoding="utf-8") as f:
            f.write(f"执行时间: {now_str}\
")
            f.write(f"命令: {' '.join(cmd)}\
")
            f.write("=" * 50 + "\
")
            f.write(output)
            f.write("\
" + "=" * 50 + "\
")
            f.write(f"退出码: {result.returncode}\
")

    except Exception as e:
        error_msg = f"[scheduler] 调用 {SCRIPT_PATH} 失败: {e}\
"
        print(error_msg, end="")
        with open(log_filepath, "w", encoding="utf-8") as f:
            f.write(error_msg)

    now_local = datetime.now(tz)
    print(f"[{now_local.strftime('%Y-%m-%d %H:%M:%S %Z')}] 暂停脚本执行结束")


def main():
    ensure_logs_dir()

    cron_expr, tz_name = load_config()
    tz = get_timezone(tz_name)

    itr = croniter(cron_expr, datetime.now(tz))
    next_time = itr.get_next(datetime)

    last_mtime = safe_get_mtime(CONFIG_PATH)

    print(f"[scheduler] 使用时区: {tz_name}")
    print(f"[scheduler] 使用 cron 表达式: {cron_expr}")
    print(f"[scheduler] 日志文件夹: {LOGS_DIR}")
    print(f"[scheduler] 下次执行时间: {next_time}")

    while True:
        cur_mtime = safe_get_mtime(CONFIG_PATH)
        if cur_mtime is not None and last_mtime is not None and cur_mtime != last_mtime:
            last_mtime = cur_mtime
            try:
                new_cron, new_tz_name = load_config()
                new_tz = get_timezone(new_tz_name)

                if new_cron != cron_expr or new_tz_name != tz_name:
                    cron_expr, tz_name, tz = new_cron, new_tz_name, new_tz
                    itr = croniter(cron_expr, datetime.now(tz))
                    next_time = itr.get_next(datetime)
                    print(f"[scheduler] 检测到配置变更，已热加载: tz={tz_name}, cron={cron_expr}")
                    print(f"[scheduler] 下次执行时间: {next_time}")
            except Exception as e:
                print(f"[scheduler] 配置热加载失败: {e}")

        now = datetime.now(tz)
        if now >= next_time:
            run_pause_script(tz)
            itr = croniter(cron_expr, datetime.now(tz))
            next_time = itr.get_next(datetime)
            print(f"[scheduler] 下次执行时间: {next_time}")

        time.sleep(1)


if __name__ == "__main__":
    main()
