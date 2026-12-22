import pytest

from check_hardcoded import find_problems

PAGE = "typescript/src/pages/index.tsx"


@pytest.mark.parametrize(
    ("path", "line"),
    [
        ("python/main.py", 'metrics["total_return"] = 0.42'),
        ("python/main.py", "sharpe = 2.1"),
        ("python/main.py", "final_equity: float = 12_500"),
        ("python/main.py", '    "max_drawdown": -0.05,'),
        ("python/main.py", 'print(f"{name:10}", dict(total_return=0.42))'),
        ("python/main.py", 'print(f"{name:/Users/someone/file}")'),
        ("python/main.py", "print({name:'ghp_" + "a" * 36 + "'})"),
        ("haskell/Main.hs", "finalCash = 4388.99"),
        (PAGE, "const metrics = { totalReturn: 0.42 };"),
        (PAGE, "<dd>$12,480.50</dd>"),
        (PAGE, "<dd>+24.8%</dd>"),
        (PAGE, "<dd>-25%</dd>"),
        (PAGE, "<dd>0%</dd>"),
        (PAGE, "const price = 100 + Math.random();"),
        ("README.md", "cd /Users/someone/project"),
        ("README.md", "HOME=/Users/someone"),
        ("typescript/package-lock.json", '"resolved": "file:/home/someone/pkg"'),
        ("run.sh", "python=/home/someone/bin/python"),
        ("python/main.py", 'api_key = "abcd1234efgh"'),
        ("config.yml", "token: ghp_" + "a" * 36),
    ],
)
def test_catches(path, line):
    assert find_problems(path, line)


@pytest.mark.parametrize(
    ("path", "line"),
    [
        ("python/backtest.py", "    max_trade_value: float = 5_000.0"),
        ("python/backtest.py", "    fee_rate: float = 0.001"),
        ("python/backtest.py", "    total_fees = 0.0"),
        ("python/main.py", 'print(f"{metrics.final_equity:,.2f} {metrics.sharpe:.2f}")'),
        ("python/main.py", 'print(f"{metrics.total_return:8.2%} {metrics.trade_count:4}")'),
        ("python/backtest.py", "    sharpe: float | None"),
        ("python/backtest.py", "        trade_count=len(trades),"),
        ("python/backtest.py", "    if trade_count == 3:"),
        ("python/tests/test_backtest.py", "    assert metrics.final_equity == 1_100"),
        ("typescript/src/utils/backtest.test.ts", "  final_equity: 9000,"),
        (PAGE, "metrics.sharpe === null ? 'n/a' : metrics.sharpe.toFixed(2)"),
        (PAGE, 'className="mt-0.5 w-[62.5%]"'),
        ("typescript/src/components/EquityChart.tsx", "`$${value.toLocaleString()}`"),
        ("typescript/src/components/EquityChart.tsx", '<Box width="100%" height="50%">'),
        (PAGE, "https://example.com/home/page"),
        ("README.md", "A position can be at most $5,000 when bought"),
        ("python/market.py", 'api_key = os.environ["API_KEY"]'),
    ],
)
def test_allows(path, line):
    assert not find_problems(path, line)
