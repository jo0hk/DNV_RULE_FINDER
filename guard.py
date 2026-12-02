"""
guard.py — LLM이 뽑은 입력값을 문장과 대조하는 안전장치 (LLM을 쓰지 않는다)

    LLM이 함수와 입력값을 고른 뒤, 공식 엔진이 계산하기 전에 코드로 세 가지를 확인한다.

    1. 강재 등급   문장에 등급(D36, AH36, grade A, mild steel ...)이 있으면 R_eH를 규정 표에서 코드가 정한다.
                   LLM이 다른 값을 골랐으면 표 값으로 바꾸고 그 사실을 결과의 주의 사항에 남긴다.
    2. 단면 형상   문장에 형상(bulb, T-bar, angle ...)이 있으면 그 형상으로 정한다.
    3. 지어낸 숫자 입력값은 문장에 있는 숫자여야 한다 (0.15 N/mm2 → 150 kN/m2 같은 단위 환산은 인정).
                   문장의 숫자 하나는 입력 하나에만 쓴다. 근거가 없으면 계산하지 않고 무엇이 없는지 알린다.

    확인하지 않는 것: 문장에 있는 숫자를 엉뚱한 칸에 넣은 경우, 응력의 부호, 공식·위치·끝단 조건 선택이 맞는지.
"""
import re

from formulas import FORMULAS
from formulas.hull import GRADE_REF, GRADE_REH, PROFILE_FU

# ------------------------------------------------------------------ 문장 속 숫자와 단위
# 단위 → (종류, 기준 단위로 바꾸는 배수). 기준: 길이 m, 응력·압력 N/mm2
UNITS = {"mm": ("length", 0.001), "cm": ("length", 0.01), "m": ("length", 1.0),
         "n/mm2": ("stress", 1.0), "mpa": ("stress", 1.0), "kn/m2": ("stress", 0.001), "kpa": ("stress", 0.001),
         "n/m2": ("stress", 1e-6), "pa": ("stress", 1e-6), "bar": ("stress", 0.1)}
UNIT_WORDS = [(r"millimet(?:er|re)s?", "mm"), (r"centimet(?:er|re)s?", "cm"), (r"met(?:er|re)s?", "m"),
              (r"n\s*/\s*mm\s*(?:\^|\*\*)?\s*[2²]", "n/mm2"), (r"kn\s*/\s*m\s*(?:\^|\*\*)?\s*[2²]", "kn/m2"),
              (r"n\s*/\s*m\s*(?:\^|\*\*)?\s*[2²]", "n/m2"),
              (r"mpa", "mpa"), (r"kpa", "kpa"), (r"pa", "pa"), (r"bar", "bar"), (r"mm", "mm"), (r"cm", "cm"), (r"m", "m")]
UNIT_RES = [(re.compile(r"[\s-]*" + word + r"(?![A-Za-z0-9/²^])", re.I), unit) for word, unit in UNIT_WORDS]
# 글자에 붙은 숫자(A36, R1, AC-II, kN/m2의 2)는 값이 아니다. 1,200 같은 쉼표는 천 단위로 읽는다
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9.²^])(?<![A-Za-z]-)(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)")
TOLERANCE = 0.005          # 단위 환산·반올림 차이


def numbers(sentence):
    """문장에서 (값, 단위 | None) 목록을 뽑는다"""
    found = []
    for match in NUMBER_RE.finditer(sentence):
        unit = next((u for regex, u in UNIT_RES if regex.match(sentence, match.end())), None)
        found.append((float(match.group(1).replace(",", "")), unit))
    return found


def supports(value, param_unit, number, number_unit):
    """문장 속 숫자 하나가 입력값의 근거가 되는가 (단위 환산 포함, 부호는 보지 않는다)"""
    def close(x):
        return abs(abs(value) - x) <= TOLERANCE * max(abs(value), 1e-12)

    kind, factor = UNITS.get(param_unit.lower(), (None, 1.0))
    if number_unit is None:                      # 단위를 안 쓴 숫자: 그대로, 또는 mm↔m, N/mm2↔kN/m2 환산
        return close(number) or (kind is not None and (close(number * 1000) or close(number / 1000)))
    number_kind, number_factor = UNITS[number_unit]
    return kind == number_kind and close(number * number_factor / factor)


def unsupported(needed, found, shared=()):
    """근거가 없는 입력 이름들. 문장의 숫자 하나는 입력 하나에만 쓴다 (이분 매칭).
    needed: {이름: (값, 단위)},  shared: 숫자 하나를 같이 써도 되는 이름들 (정사각형 판)"""
    options = {name: [i for i, (n, u) in enumerate(found) if supports(value, unit, n, u)]
               for name, (value, unit) in needed.items()}
    owner = {}

    def assign(name, seen):
        for i in options[name]:
            if i in seen:
                continue
            seen.add(i)
            if i not in owner or assign(owner[i], seen):
                owner[i] = name
                return True
        return False

    missing = [name for name in needed if not assign(name, set())]
    if len(shared) == 2 and needed.keys() >= set(shared) and needed[shared[0]] == needed[shared[1]]:
        if not set(shared) <= set(missing):
            missing = [name for name in missing if name not in shared]
    return missing


# ------------------------------------------------------------------ 강재 등급
HIGH_RE = re.compile(r"\b(?:NV|VL)?\s?([ADEF])-?H?(32|36|40|47)(?:-?Z\d{0,2})?\b", re.I)
HIGH_SPACED_RE = re.compile(r"\b([ADEF])H[\s-](32|36|40|47)\b")             # "AH 36"
NORMAL_RE = re.compile(r"\bgrades?\s+(?:NV\s+|VL\s+)?([ABDE])\b(?!\s?-?\d)|\b(?:NV\s+|VL\s+)([ABDE])\b(?!\s?-?\d)"
                       r"|\b([ABDE])[\s-]grade\b|\b(?:in|of|from|to|with)\s+([ABDE])\s+steel\b")
MILD_RE = re.compile(r"\bmild[\s-]+steel\b|\bnormal[\s-]+(?:tensile\s+)?strength\b", re.I)
YIELD_RE = re.compile(r"(?:\bR_?eH\b|\byield(?:\s+(?:stress|strength|point))?(?:\s+limit)?)[^\d;,.]{0,20}(\d{3}(?:\.\d+)?)", re.I)


def steel_grades(sentence):
    """문장에 나온 강재 등급 → {등급 표기: R_eH}. 문장 첫머리의 관사 A("A steel ship")는 등급으로 보지 않는다"""
    found = {}
    for regex in (HIGH_RE, HIGH_SPACED_RE):
        for match in regex.finditer(sentence):
            grade = (match.group(1) + match.group(2)).upper()
            found[grade] = GRADE_REH[grade]
    for match in NORMAL_RE.finditer(sentence):
        grade = next(g for g in match.groups() if g)
        found[grade] = GRADE_REH[grade]
    if MILD_RE.search(sentence):
        found["normal strength steel"] = GRADE_REH["A"]
    return found


# ------------------------------------------------------------------ 단면 형상
PROFILE_RES = {
    "bulb": re.compile(r"\bbulbs?\b|\bHP\s?\d|\bholland\s+profile", re.I),
    "L": re.compile(r"\b(?:inverted|unequal|equal)\s+angles?\b|\bangle\s*(?:\(L\)|bars?|profiles?|sections?|stiffeners?|longitudinals?)"
                    r"|\bL[\s-](?:bars?|profiles?|sections?|shaped?)\b|\bunsymmetrical\b", re.I),
    "flat_or_T": re.compile(r"\bflat[\s-]?bars?\b|\bT[\s-](?:bars?|profiles?|sections?|shaped?|beams?)\b"
                            r"|\btees?\b(?:[\s-](?:bars?|profiles?|sections?))?|(?<!un)\bsymmetrical\b", re.I),
}


def profiles(sentence):
    return [name for name, regex in PROFILE_RES.items() if regex.search(sentence)]


# ------------------------------------------------------------------ 확인
class Rejected(ValueError):
    """문장과 맞지 않아 계산하면 안 되는 입력"""

    def __init__(self, message, names=()):
        super().__init__(message)
        self.names = list(names)


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def check_grade(sentence, args):
    """R_eH를 등급표로 정한다. 반환값: 주의 사항 목록 (args를 고친다)"""
    grades, stated = steel_grades(sentence), [float(n) for n in YIELD_RE.findall(sentence)]
    reh = as_float(args.get("reh"))
    if not grades:
        return []
    values = sorted(set(grades.values()))
    if len(values) > 1:
        if reh not in values and reh not in stated:
            raise Rejected(f"The sentence names several steel grades ({', '.join(grades)}). State which one the calculation is for.", ["reh"])
        return []
    name, table = next(iter(grades)), values[0]
    if stated and any(s != table for s in stated):
        raise Rejected(f"The stated yield stress ({', '.join(f'{s:g}' for s in stated)} N/mm2) does not match grade {name} "
                       f"({table:g} N/mm2, {GRADE_REF}).", ["reh"])
    if reh == table:
        return []
    args["reh"] = table
    read = "did not read a value" if reh is None else f"read {reh:g} N/mm2"
    return [f"R_eH was set to {table:g} N/mm2 for {name} from {GRADE_REF} (the language model {read})."]


def check_profile(sentence, args):
    found = profiles(sentence)
    chosen = args.get("profile")
    if len(found) > 1:
        if chosen not in found:
            raise Rejected("The sentence names several profile types. State which one the calculation is for.", ["profile"])
        return []
    if found:
        if chosen == found[0]:
            return []
        args["profile"] = found[0]
        return [f"Profile was set to {PROFILE_FU[found[0]][1]} as stated in the sentence."]
    if chosen not in (None, "flat_or_T"):        # 문장에 없는 형상을 LLM이 고름
        raise Rejected("The profile type is not stated in the sentence (flat bar, T, bulb or L).", ["profile"])
    return []


def check(sentence, name, args):
    """LLM이 고른 함수 호출을 문장과 대조한다.
    반환값: (고친 입력, 주의 사항 목록). 계산하면 안 되면 Rejected"""
    args, notes = dict(args), []
    params = {p.name: p for p in FORMULAS[name].params}
    if "reh" in params:
        notes += check_grade(sentence, args)
    if "profile" in params:
        notes += check_profile(sentence, args)

    needed = {}
    for param in params.values():
        value = as_float(args.get(param.name)) if param.choices is None else None
        if value is None or (param.default is not None and value == param.default):
            continue                              # 선택형, 빠진 값(엔진이 막음), 기본값(응력 0)
        if param.name == "reh" and value in steel_grades(sentence).values():
            continue                              # 등급이 근거
        needed[param.name] = (value, param.unit)
    square = ("panel_length", "panel_breadth") if re.search(r"\bsquare\b", sentence, re.I) else ()
    missing = unsupported(needed, numbers(sentence), square)
    if missing:
        listed = ", ".join(f"{params[n].symbol} ({params[n].description}, {params[n].unit})" for n in missing)
        raise Rejected(f"Not stated in the sentence: {listed}.", missing)
    return args, notes
