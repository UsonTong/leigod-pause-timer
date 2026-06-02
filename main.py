from leigod_timer.config import load_accounts
from leigod_timer.pause_service import run_all_accounts


def main() -> int:
    try:
        accounts = load_accounts()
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
