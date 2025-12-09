import time
import uuid
import argparse
from typing import List, Dict, Optional

from database_manager import get_database_manager
from models import FundTransaction


def load_existing_transactions(dbm) -> List[Dict]:
    try:
        return dbm.get_fund_transactions(limit=100000)
    except Exception:
        return []


def build_events_from_trades(dbm) -> List[Dict]:
    """
    从 trades 表构建应有的资金事件：
    - 开仓：withdraw 正数，amount=margin_used，note="<symbol> 开仓占用保证金"
    - 平仓：deposit 金额=realized_pnl（正=盈利，负=亏损），note="<symbol> 平仓盈亏"
    """
    events: List[Dict] = []
    trades = dbm.get_trades(limit=100000)
    for t in trades:
        # 开仓事件
        if t.entry_time and t.margin_used and t.margin_used > 0:
            events.append({
                'kind': 'withdraw',
                'symbol': t.symbol,
                'amount': float(t.margin_used),
                'timestamp': float(t.entry_time),
                'note': f"{t.symbol} 开仓占用保证金",
            })

        # 平仓事件（仅针对已关闭交易）
        if t.status == 'closed' and t.exit_time and t.realized_pnl is not None:
            events.append({
                'kind': 'deposit',
                'symbol': t.symbol,
                'amount': float(t.realized_pnl),
                'timestamp': float(t.exit_time),
                'note': f"{t.symbol} 平仓盈亏",
            })

    # 时间升序
    events.sort(key=lambda e: e['timestamp'])
    return events


def dedupe_events(existing: List[Dict], events: List[Dict]) -> List[Dict]:
    """避免重复插入：按 (kind, amount, timestamp, note) 近似匹配去重"""
    def key(r: Dict) -> tuple:
        return (r.get('type') or r.get('kind'), round(float(r.get('amount', 0)), 8), round(float(r.get('timestamp', 0)), 3), (r.get('note') or '').strip())

    existing_keys = set(key(r) for r in existing)
    filtered = [e for e in events if key(e) not in existing_keys]
    return filtered


def apply_with_running_balance(dbm, base_balance: Optional[float], new_events: List[Dict]) -> int:
    """
    以给定的起始余额为基准，顺序重建 balance_before/after 并写入数据库。
    如果未提供起始余额，则尝试从现有 fund_transactions 的最早一条的 balance_before 获取；
    若不存在，则回退到 1000.0。
    """
    existing = load_existing_transactions(dbm)
    if base_balance is None:
        if existing:
            base_balance = float(existing[-1]['balance_before'])  # existing按时间倒序返回，最末为最早
        else:
            base_balance = 1000.0

    running = float(base_balance)
    inserted = 0

    for e in new_events:
        amount = float(e['amount'])
        kind = e['kind']

        # withdraw 正数 = 资金流出；deposit 正数 = 资金流入；deposit 负数 = 亏损
        before = running
        if kind == 'withdraw':
            after = before - amount
        elif kind == 'deposit':
            after = before + amount
        else:
            # 未知类型，跳过
            continue

        txn = FundTransaction(
            id=f"ft_{uuid.uuid4().hex}",
            type='withdraw' if kind == 'withdraw' else 'deposit',
            amount=amount,
            balance_before=before,
            balance_after=after,
            timestamp=e['timestamp'],
            note=e['note'],
            status='completed'
        )
        dbm.save_fund_transaction(txn)
        running = after
        inserted += 1

    return inserted


def main():
    parser = argparse.ArgumentParser(description='按 trades 重建缺失的资金流水记录，校准资金余额走势')
    parser.add_argument('--initial-balance', type=float, default=None, help='起始余额（不传则自动推断或默认1000）')
    args = parser.parse_args()

    dbm = get_database_manager()
    existing = load_existing_transactions(dbm)
    events = build_events_from_trades(dbm)
    to_insert = dedupe_events(existing, events)

    count = apply_with_running_balance(dbm, args.initial_balance, to_insert)
    print(f"已重建并插入 {count} 条资金流水记录。")


if __name__ == '__main__':
    main()