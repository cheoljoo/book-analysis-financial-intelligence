"""The book's check items. Every item has the book's point, the rule used to judge, the data, the value and a verdict.
The book (Financial Intelligence) gives few numeric limits: those added here are marked (구현)."""

import datetime as dt

import calc

OK, WARN, BAD, UNKNOWN, NA, INFO = "충족", "주의", "위반", "판단 불가", "해당 없음", "정보"
AUTO, PART, MANUAL, NONE = "자동", "일부 자동", "수동 확인", "구현 안 함"
EOK = 1e8
MARKET_PREMIUM = 0.06  # (구현) 책은 시장 기대수익률을 가정값으로 준다
STABLE_BETA = 0.65  # 책이 안정 업종의 예로 든 베타. 측정값이 이보다 낮으면 1.0 을 쓴다 (구현)
LAST = "최근12개월"
FLOWS = ("revenue", "cost_of_sales", "gross_profit", "sga", "op_income", "pretax_income", "tax", "net_income", "net_income_owner",
         "ocf", "capex", "investing_cf", "financing_cf", "dividends_paid", "buyback", "interest")

TITLE = "숫자의 진짜 의미를 읽어내는 재무제표 분석법 (Financial Intelligence, 캐런 버먼·조 나이트)"
SUMMARY_IDS = ("F05", "F19", "F28", "F29", "F30", "F31")
LIMITS = (
    "재무제표 값은 DART 표준계정 기준 자동 추출이다. 중요한 판단 전에는 원문과 대조한다.",
    "감가상각비·EBITDA·이자비용은 yfinance 연간 값이라 DART 주석과 다를 수 있고, 최근 12개월 값이 없다.",
    "주석이 필요한 항목(매출 인식 정책, 회계 가정, 채권 연령, 자본화 처리)은 '판단 불가'로 두었다.",
    "책은 판단 기준 수치를 거의 주지 않는다. (구현) 표시는 이 프로그램이 정한 값이다.",
    "업계 비교는 함께 분석한 회사끼리만 보여준다. 업계 평균이 아니다. 하이브는 비교할 동종 회사가 없다.",
    "책은 투자 매매 기준을 주지 않는다. 매수·매도에 관한 말은 모두 AI 의견이다.",
)


def eok(v):
    return "-" if v is None else f"{v / EOK:,.0f}억"


def pct(v, digits=1):
    return "-" if v is None else f"{v * 100:.{digits}f}%"


def times(v):
    return "-" if v is None else f"{v:,.2f}배"


def day(v):
    return "-" if v is None else f"{v:,.0f}일"


class Company:
    """FY years plus the last twelve months: flows of four quarters, balances of the newest quarter."""

    def __init__(self, d):
        self.d = d
        self.p = {k[:4]: dict(v) for k, v in list(d["fy"].items())[-4:]}
        quarters = sorted(d["q"])
        self.latest_q = quarters[-1]
        last = dict(d["q"][self.latest_q])
        for m in FLOWS:
            values = [d["q"][k].get(m) for k in quarters[-4:]]
            last.pop(m, None)
            if None not in values:
                last[m] = sum(values)
        self.p[LAST] = last
        self.labels = list(self.p)
        year_ago = f"{int(self.latest_q[:4]) - 1}{self.latest_q[4:]}"
        self.before = {LAST: d["q"].get(year_ago, {})}
        for prev, now in zip(self.labels, self.labels[1:-1]):
            self.before[now] = self.p[prev]
        shares = d["shares"]
        common, pref = shares.get("common") or {}, shares.get("preferred") or {}
        self.price = d["price"][-1]["close"]
        self.market_cap = (common["issued"] - (common.get("treasury") or 0)) * self.price + (
            (pref.get("issued") or 0) - (pref.get("treasury") or 0)) * (d["preferred_price"] or self.price)

    def get(self, label, metric):
        return self.p[label].get(metric)

    def average(self, label, metric):
        now, then = self.get(label, metric), self.before.get(label, {}).get(metric)
        return now if then is None else None if now is None else (now + then) / 2

    def over(self, fn):
        return [fn(label) for label in self.labels]

    def of(self, a, b):
        return self.over(lambda y: calc.ratio(self.get(y, a), self.get(y, b)))

    def table(self, rows):
        return {"head": ["항목"] + self.labels, "rows": rows}

    def chart(self, title, series, unit, ref=None):
        scale = {"억원": 1 / EOK, "%": 100}.get(unit, 1)
        return {"kind": "bar", "title": title, "unit": unit, "labels": self.labels,
                "series": [(n, [None if v is None else v * scale for v in vs]) for n, vs in series], "ref": ref}


def item(ident, group, title, book, page, status, rule, data="", formula="", verdict=INFO, result="", table=None, chart=None, value="-"):
    return dict(id=ident, group=group, title=title, book=book, page=page, status=status, rule=rule, data=data, formula=formula,
                verdict=verdict, result=result, table=table, chart=chart, value=value)


def trend(values):
    """"2022 → 최근" as text for the first and last known value."""
    known = [v for v in values if v is not None]
    return (known[0], known[-1]) if known else (None, None)


def judge(value, warn=False, bad=False):
    return UNKNOWN if value is None else BAD if bad else WARN if warn else OK


def investor(c):
    out = []
    rev = c.over(lambda y: c.get(y, "revenue"))
    year_ago = c.before[LAST]
    last_q = c.d["q"][c.latest_q]
    ttm_growth = None
    full = rev[-2]
    growth = None if rev[-1] is None or not full else rev[-1] / full - 1
    fy_growth = rev[-2] / rev[-3] - 1
    quarter_growth = calc.ratio(last_q.get("revenue"), year_ago.get("revenue"))
    out.append(item(
        "F01", "투자자의 빅 5", "매출 성장", "상장기업에는 성장이 기대된다. 지속적인 연 10% 는 매우 좋은 편", "25장", AUTO,
        "전년보다 줄면 주의. 10% 이상이면 아주 좋음", "연간·최근 12개월 매출액", "최근 연도 / 전년 − 1",
        judge(fy_growth, warn=fy_growth < 0),
        f"{c.labels[-2]}년 {pct(fy_growth)}, 최근 12개월 / {c.labels[-2]}년 {pct(growth)}, 최근 분기 전년 동기 대비 {pct(None if quarter_growth is None else quarter_growth - 1)}",
        c.table([["매출액"] + [eok(v) for v in rev]]), c.chart("매출액", [("매출액", rev)], "억원"), pct(fy_growth)))

    eps = c.over(lambda y: c.get(y, "eps") if y != LAST else None)
    g = None if eps[-2] is None or eps[-3] is None or eps[-3] <= 0 or eps[-2] <= 0 else eps[-2] / eps[-3] - 1
    out.append(item(
        "F02", "투자자의 빅 5", "주당순이익(EPS)", "다른 조건이 같으면 EPS 증가는 주가 상승의 전조", "25장", AUTO,
        "전년보다 늘고 흑자면 충족, 줄거나 적자면 주의", "DART 기본주당이익", "최근 연도 EPS 의 증감",
        UNKNOWN if eps[-2] is None else WARN if eps[-2] <= 0 or (eps[-3] is not None and eps[-2] < eps[-3]) else OK,
        f"{c.labels[-3]}년 {eps[-3] or 0:,.0f}원 → {c.labels[-2]}년 {eps[-2] or 0:,.0f}원" + ("" if g is None else f" ({pct(g)})"),
        c.table([["EPS(원)"] + ["-" if v is None else f"{v:,.0f}" for v in eps]]), None, "-" if eps[-2] is None else f"{eps[-2]:,.0f}원"))

    annual = [c.d["annual"].get(y, {}) for y in c.labels[:-1]] + [{}]
    ebitda = [a.get("ebitda") for a in annual]
    out.append(item(
        "F03", "투자자의 빅 5", "EBITDA", "미래 영업현금흐름의 지표. 조작은 가능하지만 순이익보다 어렵다", "25장, 09장", PART,
        "전년보다 늘고 플러스면 충족", "yfinance 연간 정규화 EBITDA", "이자·세금·감가상각·감모상각 차감 전 이익",
        UNKNOWN if ebitda[-2] is None else WARN if ebitda[-2] <= 0 or (ebitda[-3] and ebitda[-2] < ebitda[-3]) else OK,
        f"{c.labels[-3]}년 {eok(ebitda[-3])} → {c.labels[-2]}년 {eok(ebitda[-2])}",
        c.table([["EBITDA"] + [eok(v) for v in ebitda]]), None, eok(ebitda[-2])))

    fcf = c.over(lambda y: None if None in (c.get(y, "ocf"), c.get(y, "capex")) else c.get(y, "ocf") - c.get(y, "capex"))
    out.append(item(
        "F04", "투자자의 빅 5", "잉여현금흐름(FCF)", "꾸준히 늘면 자체 자금으로 성장할 여력이 있다. 버핏의 주주이익에 해당", "15장, 툴박스", AUTO,
        "플러스면 충족, 마이너스면 주의(외부 자금 필요)", "영업현금흐름, 설비·무형자산 취득", "영업현금흐름 − 순자본적 지출",
        judge(fcf[-1], warn=fcf[-1] is not None and fcf[-1] < 0), f"최근 12개월 {eok(fcf[-1])}",
        c.table([["영업현금흐름"] + [eok(c.get(y, "ocf")) for y in c.labels], ["자본적 지출"] + [eok(c.get(y, "capex")) for y in c.labels],
                 ["잉여현금흐름"] + [eok(v) for v in fcf]]),
        c.chart("잉여현금흐름", [("FCF", fcf)], "억원"), eok(fcf[-1])))

    def rotc_of(y):
        op, pre, tax = c.get(y, "op_income"), c.get(y, "pretax_income"), c.get(y, "tax")
        rate = tax / pre if pre and pre > 0 and tax is not None and 0 <= tax / pre < 0.5 else 0.242
        capital = c.average(y, "equity")
        if op is None or capital is None:
            return None
        return calc.ratio(calc.nopat(op, rate), capital + (c.average(y, "debt") or 0))

    rotc = c.over(rotc_of)
    roe = c.over(lambda y: calc.ratio(c.get(y, "net_income"), c.average(y, "equity")))
    rf = (c.d["rf"] or 3.5) / 100
    out.append(item(
        "F05", "투자자의 빅 5", "ROTC 와 ROE", "투자를 정당화할 만큼 버는가. ROE 는 무위험 금리보다 충분히 높아야 하고 부채비율과 함께 본다", "21장, 25장", AUTO,
        f"ROE 가 국고채 5년 + 3%p(구현) 이상이면 충족", "영업이익, 법인세, 평균 자본, 이자부채", "ROTC = 세후영업이익 / (자본 + 이자부채), ROE = 순이익 / 평균 자본",
        judge(roe[-1], warn=roe[-1] is not None and roe[-1] < rf + 0.03), f"최근 12개월 ROE {pct(roe[-1])}, ROTC {pct(rotc[-1])}, 국고채 5년 {pct(rf, 2)}",
        c.table([["ROE"] + [pct(v) for v in roe], ["ROTC"] + [pct(v) for v in rotc]]),
        c.chart("ROE 와 ROTC", [("ROE", roe), ("ROTC", rotc)], "%"), pct(roe[-1])))
    return out, rotc


def profitability(c):
    out = []
    margins = (("F06", "매출총마진", "gross_profit", "제품·서비스의 기본 수익성. 하락하면 원가 상승, 할인, 분류 변경을 확인", "09장, 21장"),
               ("F07", "영업이익마진", "op_income", "영업을 얼마나 잘 운영하는가. 원가·비용이 매출보다 빨리 늘면 하락", "21장"),
               ("F08", "순이익마진", "net_income", "모든 대금·이자·세금 뒤에 남는 몫. 과거 및 유사 기업과 비교", "21장"))
    for ident, name, metric, book, page in margins:
        values = c.of(metric, "revenue")
        change = None if None in (values[-1], values[-2]) else values[-1] - values[-2]
        out.append(item(
            ident, "수익성", name, book, page, AUTO, "직전 연도보다 2%p(구현) 넘게 떨어지거나 마이너스면 주의",
            "손익계산서", f"{name.replace('마진', '')} / 매출액",
            judge(values[-1], warn=values[-1] is not None and (values[-1] < 0 or (change or 0) < -0.02)),
            f"{c.labels[-2]}년 {pct(values[-2])} → 최근 12개월 {pct(values[-1])}",
            c.table([[name] + [pct(v) for v in values]]), c.chart(name, [(name, values)], "%"), pct(values[-1])))

    roa = c.over(lambda y: calc.ratio(c.get(y, "net_income"), c.average(y, "assets")))
    turn = c.over(lambda y: calc.ratio(c.get(y, "revenue"), c.average(y, "assets")))
    out.append(item(
        "F09", "수익성", "총자산이익률(ROA)", "자산을 이익에 얼마나 효과적으로 쓰는가. 지나치게 높아도 투자 지연·부외자산 신호", "21장", AUTO,
        "마이너스면 주의. 25% 초과(구현)면 투자 지연이나 장부 밖 자산이 없는지 확인(주의)", "순이익, 평균 자산", "순이익 / 자산",
        judge(roa[-1], warn=roa[-1] is not None and (roa[-1] < 0 or roa[-1] > 0.25)), f"최근 12개월 {pct(roa[-1])}",
        c.table([["ROA"] + [pct(v) for v in roa]]), None, pct(roa[-1])))
    net = c.of("net_income", "revenue")
    out.append(item(
        "F10", "수익성", "ROA 분해: 순이익마진 × 총자산회전율", "마진을 올리기 어려우면 재고·매출채권·설비를 관리해 회전율을 올린다", "툴박스(20장대)", AUTO,
        "ROA 변화가 마진 때문인지 회전율 때문인지 본다", "순이익, 매출, 평균 자산", "ROA = (순이익/매출) × (매출/자산)", INFO,
        f"최근 12개월 마진 {pct(net[-1])} × 회전율 {times(turn[-1])}",
        c.table([["순이익마진"] + [pct(v) for v in net], ["총자산회전율"] + [times(v) for v in turn]]), None, times(turn[-1])))

    outside = c.over(lambda y: None if None in (c.get(y, "pretax_income"), c.get(y, "op_income")) else c.get(y, "pretax_income") - c.get(y, "op_income"))
    op = c.get(LAST, "op_income")
    large = outside[-1] is not None and op and abs(outside[-1]) > 0.15 * abs(op)
    out.append(item(
        "F11", "수익성", "일회성·영업 외 손익", "일회성 비용·이익은 이익을 크게 흔든다. 해마다 반복되면 예외가 아니다. 환입과 빅 배스에 주의", "08장", PART,
        "영업 밖 손익이 영업이익의 15%(구현)를 넘으면 주의하고 주석에서 내용을 확인", "영업이익, 법인세차감전순이익", "세전이익 − 영업이익",
        judge(outside[-1], warn=bool(large)), f"최근 12개월 영업이익 {eok(op)}, 영업 밖 손익 {eok(outside[-1])}",
        c.table([["영업 밖 손익"] + [eok(v) for v in outside]]), c.chart("영업 밖 손익", [("영업 밖 손익", outside)], "억원"), eok(outside[-1])))
    return out


def safety(c):
    out = []
    debt = c.of("liabilities", "equity")
    out.append(item(
        "F12", "부채", "부채비율", "업종마다 다르며 1을 넘는 회사가 많다. 너무 높으면 추가 차입이 어렵다", "22장", AUTO,
        "2배(구현) 초과면 주의", "재무상태표", "부채총계 / 자본총계", judge(debt[-1], warn=debt[-1] is not None and debt[-1] > 2),
        f"최근 {times(debt[-1])}", c.table([["부채비율"] + [times(v) for v in debt]]), None, times(debt[-1])))

    def coverage(y):
        interest = c.d["annual"].get(y, {}).get("interest_expense") if y != LAST else c.get(y, "interest")
        return calc.ratio(c.get(y, "op_income"), interest)

    cover = c.over(coverage)
    out.append(item(
        "F13", "부채", "이자보상배율", "1에 가까우면 이익 대부분이 이자로 나간다. 높으면 상환 여력", "22장", PART,
        "1배 미만 위반, 2배(구현) 미만 주의", "영업이익, 이자비용(연간 yfinance, 최근 12개월은 이자 지급액)", "영업이익 / 이자비용",
        judge(cover[-1], warn=cover[-1] is not None and cover[-1] < 2, bad=cover[-1] is not None and cover[-1] < 1),
        f"최근 12개월 {times(cover[-1])}", c.table([["이자보상배율"] + [times(v) for v in cover]]), None, times(cover[-1])))

    current = c.of("current_assets", "current_liabilities")
    out.append(item(
        "F14", "유동성", "유동비율", "1 미만이면 1년 안에 현금이 바닥날 수 있다. 1 부근도 낮고, 지나치게 높으면 현금을 놀리는 것", "23장", AUTO,
        "1 미만 위반, 1.3(구현) 미만 주의, 3(구현) 초과면 현금을 놀리는지 확인(주의)", "재무상태표", "유동자산 / 유동부채",
        judge(current[-1], warn=current[-1] is not None and (current[-1] < 1.3 or current[-1] > 3), bad=current[-1] is not None and current[-1] < 1),
        f"최근 {times(current[-1])}", c.table([["유동비율"] + [times(v) for v in current]]),
        c.chart("유동비율", [("유동비율", current)], "배", (1, "1배")), times(current[-1])))

    quick = c.over(lambda y: None if None in (c.get(y, "current_assets"), c.get(y, "inventory")) else
                   calc.ratio(c.get(y, "current_assets") - c.get(y, "inventory"), c.get(y, "current_liabilities")))
    out.append(item(
        "F15", "유동성", "당좌비율", "재고를 팔지 않고 단기부채를 갚을 수 있는가. 1보다 뚜렷이 높기를 기대", "23장", AUTO,
        "1 미만이면 주의", "재무상태표", "(유동자산 − 재고) / 유동부채", judge(quick[-1], warn=quick[-1] is not None and quick[-1] < 1),
        f"최근 {times(quick[-1])}", c.table([["당좌비율"] + [times(v) for v in quick]]), None, times(quick[-1])))
    return out


def efficiency(c):
    out = []
    dii = c.over(lambda y: calc.days(c.average(y, "inventory"), c.get(y, "cost_of_sales")))
    dso = c.over(lambda y: calc.days(c.get(y, "receivables"), c.get(y, "revenue")))
    dpo = c.over(lambda y: calc.days(c.get(y, "payables"), c.get(y, "cost_of_sales")))

    def longer(values, limit=1.2):
        return None not in (values[-1], values[-2]) and values[-1] > values[-2] * limit

    for ident, name, values, book, page, rule, formula, warn in (
            ("F16", "재고자산 회전기간(DII)", dii, "짧을수록 현금이 덜 묶인다. 품절은 피해야 한다", "24장, 29장",
             "직전 연도보다 20%(구현) 넘게 길어지면 주의", "평균 재고 / (매출원가/360)", longer(dii)),
            ("F17", "매출채권 회전기간(DSO)", dso, "급증하면 품질 불만, 느슨한 결제조건, 회수 부실, 고객 자금난, 기만 가능성을 점검", "24장, 29장",
             "직전 연도보다 20%(구현) 넘게 길어지면 주의", "기말 매출채권 / (매출/360)", longer(dso)),
            ("F18", "매입채무 회전기간(DPO)", dpo, "길면 현금에 유리하나 거래처 관계·가격이 나빠질 수 있다", "24장, 30장",
             "DPO 가 DSO 보다 길고 늘고 있으면 이유를 확인(주의)", "기말 매입채무 / (매출원가/360)",
             None not in (dpo[-1], dpo[-2], dso[-1]) and dpo[-1] > dso[-1] and dpo[-1] > dpo[-2])):
        out.append(item(
            ident, "효율성·운전자본", name, book, page, AUTO, rule, "재무제표 (1년 = 360일)", formula, judge(values[-1], warn=warn),
            f"{c.labels[-2]}년 {day(values[-2])} → 최근 12개월 {day(values[-1])}",
            c.table([[name] + [day(v) for v in values]]), c.chart(name, [(name, values)], "일"), day(values[-1])))

    cycle = [calc.cash_cycle(a, b, d) for a, b, d in zip(dso, dii, dpo)]
    revenue = c.get(LAST, "revenue")
    capital = None if cycle[-1] is None or not revenue else cycle[-1] * revenue / 360
    out.append(item(
        "F19", "효율성·운전자본", "현금회전주기와 필요 운전자금", "현금이 얼마나 오래 묶이는가. 하루가 큰 현금 차이다. 인수 뒤 길어지는지 본다(타이코)", "30장", AUTO,
        "직전 연도보다 10일(구현) 넘게 길어지면 주의", "DSO, DII, DPO, 일 매출", "DSO + DII − DPO, 주기 × 하루 매출",
        judge(cycle[-1], warn=None not in (cycle[-1], cycle[-2]) and cycle[-1] - cycle[-2] > 10),
        f"최근 {day(cycle[-1])}, 필요 운전자금 {eok(capital)}",
        c.table([["현금회전주기"] + [day(v) for v in cycle]]), c.chart("현금회전주기", [("CCC", cycle)], "일"), day(cycle[-1])))

    ppe = c.over(lambda y: calc.ratio(c.get(y, "revenue"), c.get(y, "ppe")))
    assets = c.over(lambda y: calc.ratio(c.get(y, "revenue"), c.get(y, "assets")))
    out.append(item(
        "F20", "효율성·운전자본", "유형자산·총자산 회전율", "높을수록 자산을 잘 쓴다. 리스는 장부 밖이라 높아 보일 수 있다", "24장", AUTO,
        "총자산회전율이 직전 연도보다 15%(구현) 넘게 떨어지면 주의", "재무상태표, 매출", "매출 / 유형자산, 매출 / 총자산",
        judge(assets[-1], warn=None not in (assets[-1], assets[-2]) and assets[-1] < assets[-2] * 0.85),
        f"최근 유형자산 {times(ppe[-1])}, 총자산 {times(assets[-1])}",
        c.table([["유형자산 회전율"] + [times(v) for v in ppe], ["총자산 회전율"] + [times(v) for v in assets]]), None, times(assets[-1])))
    return out


def cash(c):
    out = []
    ocf = c.over(lambda y: c.get(y, "ocf"))
    net = c.over(lambda y: c.get(y, "net_income"))
    out.append(item(
        "F21", "현금흐름", "이익과 영업현금흐름", "이익은 현금이 아니다. 영업현금흐름은 가장 중요한 건강 지표", "16장, 19장", AUTO,
        "영업현금흐름이 마이너스면 위반, 순이익보다 작으면 주의", "현금흐름표, 손익계산서", "영업현금흐름 vs 순이익",
        judge(ocf[-1], warn=None not in (ocf[-1], net[-1]) and ocf[-1] < net[-1], bad=ocf[-1] is not None and ocf[-1] < 0),
        f"최근 12개월 영업현금흐름 {eok(ocf[-1])}, 순이익 {eok(net[-1])}",
        c.table([["순이익"] + [eok(v) for v in net], ["영업현금흐름"] + [eok(v) for v in ocf]]),
        c.chart("순이익과 영업현금흐름", [("순이익", net), ("영업현금흐름", ocf)], "억원"), eok(ocf[-1])))

    conversion = c.over(lambda y: calc.ratio(c.get(y, "ocf"), c.get(y, "op_income")) if (c.get(y, "op_income") or 0) > 0 else None)
    out.append(item(
        "F22", "현금흐름", "현금전환 (영업현금흐름 / EBIT)", "낮으면 이익이 현금으로 잘 바뀌지 않는다. 이익을 좋게 보이게 했는지 살핀다", "25장", AUTO,
        "1배(구현) 미만이면 주의", "영업현금흐름, 영업이익", "영업현금흐름 / 영업이익", judge(conversion[-1], warn=conversion[-1] is not None and conversion[-1] < 1),
        f"최근 12개월 {times(conversion[-1])}", c.table([["현금전환"] + [times(v) for v in conversion]]), None, times(conversion[-1])))

    dep = [c.d["annual"].get(y, {}).get("depreciation_amortization") for y in c.labels[:-1]] + [None]
    capex = c.over(lambda y: c.get(y, "capex"))
    cover = calc.ratio(capex[-2], dep[-2])
    out.append(item(
        "F23", "현금흐름", "투자와 감가상각", "감가상각비가 신규 설비투자보다 크면 투자에 적극적이지 않다", "19장", PART,
        "자본적 지출 / 감가상각비가 1 미만이면 주의", "현금흐름표 자본적 지출, yfinance 감가상각비", "자본적 지출 / 감가상각·감모상각비",
        judge(cover, warn=cover is not None and cover < 1), f"{c.labels[-2]}년 {times(cover)}",
        c.table([["자본적 지출"] + [eok(v) for v in capex], ["감가상각비"] + [eok(v) for v in dep]]), None, times(cover)))

    flows = [["투자활동"] + [eok(c.get(y, "investing_cf")) for y in c.labels], ["재무활동"] + [eok(c.get(y, "financing_cf")) for y in c.labels],
             ["배당 지급"] + [eok(c.get(y, "dividends_paid")) for y in c.labels], ["자사주 매입"] + [eok(c.get(y, "buyback")) for y in c.labels]]
    financing = c.get(LAST, "financing_cf")
    out.append(item(
        "F24", "현금흐름", "투자·재무활동의 모양", "투자 규모는 미래에 대한 기대, 재무활동은 외부 자금 의존과 배당·자사주를 보여준다", "17장, 19장", AUTO,
        "영업현금흐름보다 투자가 크고 재무활동으로 메우면 외부 자금 의존(주의)", "현금흐름표", "투자·재무활동 현금흐름의 방향",
        judge(financing, warn=financing is not None and financing > 0 and (c.get(LAST, "ocf") or 0) + (c.get(LAST, "investing_cf") or 0) < 0),
        f"최근 12개월 투자 {eok(c.get(LAST, 'investing_cf'))}, 재무 {eok(financing)}", c.table(flows), None, eok(financing)))
    return out


def balance(c):
    out = []
    intangible = c.of("intangibles", "assets")
    tangible = c.over(lambda y: None if c.get(y, "intangibles") is None else c.get(y, "assets") - c.get(y, "intangibles") - c.get(y, "liabilities"))
    out.append(item(
        "F25", "재무상태표", "영업권·무형자산과 유형순가치", "영업권은 상각하지 않는다. 유형순가치가 마이너스면 위험 신호(타이코)", "11장", PART,
        "유형순가치 마이너스 위반, 무형자산이 자산의 30%(구현) 초과면 주의", "재무상태표 (영업권은 무형자산에 합쳐 표시)", "자산 − 무형자산 − 부채",
        judge(tangible[-1], warn=intangible[-1] is not None and intangible[-1] > 0.3, bad=tangible[-1] is not None and tangible[-1] < 0),
        f"무형자산 비중 {pct(intangible[-1])}, 유형순가치 {eok(tangible[-1])}",
        c.table([["무형자산 비중"] + [pct(v) for v in intangible], ["유형순가치"] + [eok(v) for v in tangible]]), None, pct(intangible[-1])))

    rows, from_profit = [], None
    years = c.labels[:-1]
    for a, b in zip(years, years[1:]):
        change = c.get(b, "equity") - c.get(a, "equity")
        earned = (c.get(b, "net_income") or 0) - (c.get(b, "dividends_paid") or 0)
        rows.append([b, eok(change), eok(earned), eok(change - earned)])
        from_profit = (change, earned)
    out.append(item(
        "F26", "재무상태표", "자본은 왜 늘었나", "자본이 늘면 이익 덕분인지 출자 덕분인지 본다. 기말 자본 = 기초 자본 + 순이익 − 배당", "12~14장", AUTO,
        "자본이 늘었고 그 대부분이 이익이면 충족, 줄었거나 출자·기타가 크면 주의", "자본총계, 순이익, 배당 지급", "자본 증감 − (순이익 − 배당)",
        UNKNOWN if not from_profit else WARN if from_profit[0] < 0 or from_profit[1] < 0.5 * from_profit[0] else OK,
        "" if not from_profit else f"{years[-1]}년 자본 증감 {eok(from_profit[0])}, 이익 − 배당 {eok(from_profit[1])}",
        {"head": ["연도", "자본 증감", "순이익 − 배당", "그 밖(출자·자사주·평가 등)"], "rows": rows}, None, eok(from_profit[0]) if from_profit else "-"))
    equity = c.get(LAST, "equity")
    out.append(item(
        "F27", "재무상태표", "상환 능력: 자본이 플러스인가", "순손실이 계속돼 부채가 자산을 넘으면 파산 후보", "14장", AUTO,
        "자본총계가 0 이하면 위반", "재무상태표", "자산 − 부채", judge(equity, bad=equity is not None and equity <= 0),
        f"자본 {eok(equity)} (자산 {eok(c.get(LAST, 'assets'))}, 부채 {eok(c.get(LAST, 'liabilities'))})", None, None, eok(equity)))
    return out


def weekly(series):
    """Last close of every ISO week of {date: value}."""
    out = {}
    for d, v in sorted(series.items()):
        out[dt.date.fromisoformat(d).isocalendar()[:2]] = v
    return out


def returns_and_cost(c, rotc):
    out = []
    stock = weekly({p["date"]: p["close"] for p in c.d["price"]})
    market = weekly(c.d["index"])
    weeks = sorted(set(stock) & set(market))[-105:]
    pairs = [(stock[b] / stock[a] - 1, market[b] / market[a] - 1) for a, b in zip(weeks, weeks[1:])]
    beta = calc.beta([s for s, _ in pairs], [m for _, m in pairs]) if len(pairs) > 50 else None
    measured = beta
    if beta is not None and beta < STABLE_BETA:
        beta = 1.0
    rf = (c.d["rf"] or 3.5) / 100
    debt, interest = c.get(LAST, "debt") or 0, c.get(LAST, "interest")
    kd = calc.ratio(interest, debt)
    kd = kd if kd is not None and 0.01 <= kd <= 0.12 else rf + 0.01
    pre, tax = c.get(LAST, "pretax_income"), c.get(LAST, "tax")
    rate = tax / pre if pre and pre > 0 and tax is not None and 0 <= tax / pre < 0.5 else 0.242
    cost = None if beta is None else calc.wacc(debt, c.market_cap, kd, rate, rf, beta, rf + MARKET_PREMIUM)
    out.append(item(
        "F28", "투자 대비 수익과 자본비용", "자본비용(WACC)", "자본 제공자를 만족시키는 최소 수익률. 실무에서는 2~3%p 를 더하기도 한다", "27장 툴박스", PART,
        f"ROTC 가 넘어야 하는 값. 측정 베타가 {STABLE_BETA} 미만이면 1.0 을 쓴다(구현)", "2년 주간 베타(코스피), 국고채 5년, 이자 지급액/이자부채, 시가총액",
        f"부채비중×이자율×(1−세율) + 자본비중×(rf + 베타×{MARKET_PREMIUM:.0%}(구현))", UNKNOWN if cost is None else INFO,
        "-" if cost is None else f"WACC {pct(cost, 2)} (베타 {beta:.2f}" + (f", 측정값 {measured:.2f}" if measured != beta else "") + f", rf {pct(rf, 2)}, 부채비용 {pct(kd, 2)}, 세율 {pct(rate)})",
        None, None, pct(cost, 2) if cost else "-"))

    capital = (c.average(LAST, "equity") or 0) + (c.average(LAST, "debt") or 0)
    spread = None if cost is None or rotc[-1] is None else rotc[-1] - cost
    out.append(item(
        "F29", "투자 대비 수익과 자본비용", "경제적 부가가치(EVA)·경제적 이익", "자본 원가까지 감당하고 남아야 진짜 이익. 계속 음수면 자본 제공자가 떠난다", "27장 툴박스", PART,
        "ROTC − WACC 가 플러스면 충족, 마이너스면 주의", "F05 의 ROTC, F28 의 WACC, 평균 (자본+이자부채)", "(ROTC − WACC) × 투하자본",
        judge(spread, warn=spread is not None and spread < 0),
        "-" if spread is None else f"ROTC {pct(rotc[-1])} − WACC {pct(cost)} = {pct(spread)}p, 경제적 이익 {eok(calc.economic_profit(rotc[-1], cost, capital))}",
        None, c.chart("ROTC 와 WACC", [("ROTC", rotc)], "%", None if cost is None else (cost * 100, f"WACC {cost:.1%}")), "-" if spread is None else pct(spread)))

    owner = c.get(LAST, "net_income_owner")
    per = c.market_cap / owner if owner and owner > 0 else None
    out.append(item(
        "F30", "시장의 평가", "PER", "상장기업의 역사적 PER 은 대략 16~18배. 높으면 성장 기대, 낮으면 낮은 기대", "25장", AUTO,
        "18배 초과면 높은 기대가 가격에 있음(주의), 그 이하는 충족. 낮다고 싸다는 뜻은 아니다", "시가총액, 최근 12개월 지배주주순이익",
        "시가총액 / 순이익", UNKNOWN if per is None else WARN if per > 18 else OK,
        f"PER {per:.1f}배" if per else "순손실이라 계산 불가", None, None, f"{per:.1f}배" if per else "-"))
    pbr = calc.ratio(c.market_cap, c.get(LAST, "equity_owner"))
    out.append(item(
        "F31", "시장의 평가", "시가총액과 장부가치", "대부분 기업은 시가총액이 장부가치보다 크다. 장부가치 근처나 아래를 찾는 투자자도 있다(버핏)", "12장, 25장", AUTO,
        "참고 지표. 판정하지 않는다", "시가총액, 지배주주지분", "시가총액 / 장부가치", INFO,
        f"시가총액 {eok(c.market_cap)}, 장부가치의 {times(pbr)}", None, None, times(pbr)))
    return out


def judgment_items(c):
    kam = c.d["audit"][-1]["key_matters"] if c.d["audit"] else ""
    rows = (
        ("F32", "매출 인식 정책", "언제 매출로 잡는지, 최근 바뀌었는지 확인. 밀어내기·인식 비율 조정 주의", "01장, 07장",
         "정책 변경이 있거나 설명이 석연치 않으면 경계", MANUAL, UNKNOWN, "감사보고서 주석 '수익인식' 확인 필요"),
        ("F33", "가정과 추정 (감가상각, 대손, 원가 배분)", "숫자를 볼 때 가정 → 추정 → 편향 → 함의를 묻는다. 감사인이 짚은 항목이 판단이 많이 들어간 곳", "02장, 11장",
         "핵심감사사항이 이익을 좌우하는 추정이면 그 숫자를 보수적으로 본다", PART, INFO, f"최근 핵심감사사항: {kam or '-'}"),
        ("F34", "비GAAP 수치와 재작성", "발표 수치가 무엇을 뺐는지 확인하고, 재작성되면 같은 기준끼리 비교", "04장, 06장",
         "회사 발표의 조정 이익을 쓰려면 조정표를 확인", MANUAL, UNKNOWN, "실적발표 자료의 조정 내역 확인 필요"),
        ("F35", "매출채권 연령 분석", "DSO 는 평균이라 실상을 가린다. 90일 넘는 채권 비중을 본다", "29~30장 툴박스",
         "오래된 채권 비중이 크거나 늘면 주의", MANUAL, UNKNOWN, "감사보고서 주석 '매출채권' 연령표 확인 필요"),
        ("F36", "비용인가 자본적 지출인가", "비용을 자산으로 올리면 이익이 부푼다(월드컴)", "01장, 14장 툴박스",
         "애매한 항목을 자산화하는 관행이 있는지 확인", MANUAL, UNKNOWN, "무형자산(개발비) 주석 확인 필요"),
        ("F37", "투자안 평가 (회수기간, NPV, IRR)", "초기 지출 → 현금흐름 추정 → NPV 우선, 민감도 분석", "26~27장",
         "회사 내부의 개별 투자안에 쓰는 방법", NONE, NA, "개별 투자안의 현금흐름은 공시되지 않아 적용하지 않음"),
        ("F38", "조직의 재무지능과 정보 공유", "숫자를 공유하고 교육하는 조직이 건강하다", "31~33장",
         "외부 데이터로 판단할 수 없다", NONE, NA, "적용하지 않음"),
    )
    return [item(i, "질문할 것(숫자 뒤의 가정)", t, b, p, s, r, "공시 주석", "", v, res) for i, t, b, p, r, s, v, res in rows]


STAGES = (
    ("1. 지급 능력", ("F12", "F13", "F14", "F15", "F25", "F27"), "위반이 있으면 다른 것보다 먼저 해결해야 한다"),
    ("2. 이익이 현금이 되는가", ("F04", "F11", "F17", "F21", "F22"), "주의 항목은 이익의 질을 의심하고 이유를 확인한다"),
    ("3. 자본비용 이상 버는가", ("F05", "F06", "F07", "F08", "F29"), "ROTC 가 WACC 를 넘어야 경제적 이익이다"),
    ("4. 효율과 추세", ("F16", "F18", "F19", "F20", "F01", "F02"), "나쁜 방향이면 추세·계획·업계와 비교해 이유를 찾는다"),
    ("5. 시장의 기대", ("F30",), "PER 이 높으면 성장이 이미 가격에 있다"),
)


def stages(items):
    by_id = {i["id"]: i for i in items}
    out = []
    for name, ids, rule in STAGES:
        bad = [i for i in ids if by_id[i]["verdict"] == BAD]
        warn = [i for i in ids if by_id[i]["verdict"] == WARN]
        unknown = [i for i in ids if by_id[i]["verdict"] == UNKNOWN]
        out.append({"name": name, "rule": rule, "verdict": BAD if bad else WARN if warn else UNKNOWN if unknown else OK, "ids": bad + warn + unknown})
    return out


def book_actions(items):
    """The book's "when this, do that" and whether it applies. The book gives no buy or sell rules."""
    v = {i["id"]: i["verdict"] for i in items}
    flag = lambda *ids: "해당: " + ", ".join(i for i in ids if v[i] in (WARN, BAD)) if any(v[i] in (WARN, BAD) for i in ids) else "해당 없음"  # noqa: E731
    return [
        ("숫자를 볼 때 (항상)", "가정, 추정, 편향, 함의를 차례로 묻는다", "02장", "해당"),
        ("비율이 나빠 보인다", "과거 추세, 계획, 업계·경쟁사와 비교해 이유를 찾는다", "20장", flag("F06", "F07", "F08", "F09", "F20")),
        ("매출총마진이 떨어진다", "원가 상승, 할인, 분류 변경 중 무엇인지 확인한다", "09장", flag("F06")),
        ("DSO 가 길어진다", "품질, 결제조건, 회수 업무, 고객 자금난, 기만 가능성을 점검하고 연령 분석을 한다", "24장, 29장", flag("F17")),
        ("이익은 있는데 현금이 부족하다", "자금 조달과 회수·지급 시점을 점검한다", "16장", flag("F21", "F22", "F04")),
        ("현금은 있는데 이익이 없다", "원가를 낮추거나 원가 증가 없이 매출을 늘린다", "16장", "해당" if v["F08"] == WARN and v["F21"] != BAD else "해당 없음"),
        ("현금이 오래 묶인다", "DSO 단축, 재고 감축, DPO 연장. 지급 연장은 거래처 관계를 함께 본다", "29~30장", flag("F16", "F19")),
        ("ROTC 가 WACC 보다 낮다", "자본 제공자를 만족시키지 못한다. 수익률을 올리거나 자본비용을 낮춘다", "27장", flag("F29")),
        ("설명이 석연치 않다", "재무 담당자에게 묻고, 답이 만족스럽지 않으면 경계한다", "07장, 31장", flag("F11")),
    ]


def run(data):
    c = Company(data)
    first, rotc = investor(c)
    items = first + profitability(c) + safety(c) + efficiency(c) + cash(c) + balance(c) + returns_and_cost(c, rotc) + judgment_items(c)
    return items
