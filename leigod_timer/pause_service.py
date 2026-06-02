from .client import LeigodClient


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
