"""Formulas of the book. Pure functions. A year is 360 days, as the book counts it."""


def ratio(a, b):
    return None if a is None or not b else a / b


def days(balance, flow):
    """회전기간(일) = 잔액 / (기간 흐름 / 360)."""
    return None if balance is None or not flow else balance / (flow / 360)


def cash_cycle(dso, dii, dpo):
    return None if None in (dso, dii, dpo) else dso + dii - dpo


def nopat(op_income, tax_rate):
    return op_income * (1 - tax_rate)


def wacc(debt, equity_value, cost_of_debt, tax_rate, rf, beta, market_return):
    """WACC = 부채비중 × 이자율 × (1 − 세율) + 자본비중 × (rf + 베타 × (시장수익률 − rf))."""
    total = debt + equity_value
    return debt / total * cost_of_debt * (1 - tax_rate) + equity_value / total * (rf + beta * (market_return - rf))


def beta(stock_returns, market_returns):
    n = len(market_returns)
    mean_s, mean_m = sum(stock_returns) / n, sum(market_returns) / n
    cov = sum((s - mean_s) * (m - mean_m) for s, m in zip(stock_returns, market_returns))
    return cov / sum((m - mean_m) ** 2 for m in market_returns)


def economic_profit(rotc, cost, capital):
    return (rotc - cost) * capital


def npv(rate, outlay, flows):
    return sum(f / (1 + rate) ** (i + 1) for i, f in enumerate(flows)) - outlay
