"""
eval/make_calc_heldout.py — 확인용(held-out) 계산 문제 세트 만들기

    calc_questions(28문제)의 결과를 보고 안전장치(guard.py)를 만들었으므로, 같은 문제로 다시 재면 점수가 부풀려진다.
    그래서 표현과 숫자가 다른 문제를 따로 만들었다. 안전장치를 만들기 전에 이 문제를 먼저 고정했고,
    이 문제의 결과를 본 뒤에는 안전장치를 고치지 않는다.

    기존 세트와 다르게 넣은 것
      - 강재 등급의 여러 표기 (AH36, NV D36, normal strength, grade B)와 다른 등급 (E47, F32)
      - 단위의 여러 표기 (kPa, MPa, bar, cm, 2,600 mm)
      - 단면 형상의 여러 표기 (HP 240x10, flat bar, inverted angle, T-bar, tee)
      - 계산과 상관없는 숫자가 섞인 문장
      - 값이 하나 이상 빠진 거부 문제 (10개)와 적용 범위 밖 문제 (2개)

실행:  python eval/make_calc_heldout.py   →  eval/calc_heldout.jsonl, eval/calc_heldout.md
"""
from make_calc_set import build

P, T, S, Z, I, K = ("plate_lateral_pressure", "min_plate_thickness", "stiffener_section_modulus",
                    "hull_girder_min_modulus", "hull_girder_min_inertia", "material_factor")

# (id, 난이도, 질문, 공식, 엔진 입력, 메모)
QUESTIONS = [
    # ---- 재료계수
    ("h01", "easy", "Material factor k for steel with ReH = 275 N/mm2?", K, {"reh": 275}, "235~315 보간"),
    ("h02", "medium", "The sheer strake is now NV E47. Give me k.", K, {"reh": 460}, "E47 -> 460"),
    ("h03", "medium", "What k do we use for EH40 deck plates when a fatigue assessment has been carried out?", K,
     {"reh": 390, "fatigue_assessed": "yes"}, "EH40 -> 390, 피로 평가 있음 0.66"),
    # ---- 최소 두께
    ("h04", "easy", "Minimum net thickness of a peak bulkhead, L = 140 m, ReH = 235 N/mm2.", T,
     {"location": "bhd_peak", "length": 140, "reh": 235}, ""),
    ("h05", "medium", "Keel plate in AH36 for a tanker of rule length 260 m: minimum net thickness?", T,
     {"location": "shell_bottom", "length": 260, "reh": 355}, "AH36 -> 355"),
    ("h06", "medium", "Non-tight bulkhead inside a ballast tank, 190 m ship, normal strength steel. "
     "What minimum net thickness applies?", T,
     {"location": "bhd_nontight_in_tank", "length": 190, "reh": 235}, ""),
    ("h07", "hard", "We are replacing the 12 mm accommodation deck (other deck, not weather or strength deck) on a 345 m vessel "
     "with F32 plates. Minimum net thickness required?", T,
     {"location": "deck_other", "length": 345, "reh": 315}, "F32 -> 315, L2 = 300, 12 mm는 무관한 숫자"),
    ("h08", "hard", "Side shell between 7.5 m and 8.5 m above TSC, rule length 210 m, NV D40 plates without fatigue assessment. "
     "Minimum net thickness?", T,
     {"location": "side_tsc+6.9_to_9.2", "length": 210, "reh": 390, "fatigue_assessed": "no"}, "TSC+6.9~9.2 구간, D40 -> 390"),
    # ---- 횡압력 판
    ("h09", "easy", "AC-I, longitudinally stiffened inner bottom plating, P = 95 kN/m2, a = 2700 mm, b = 720 mm, "
     "ReH = 355 N/mm2, sigma_hg = 0. Net thickness?", P,
     {"pressure": 95, "panel_length": 2700, "panel_breadth": 720, "reh": 355, "sigma_hg": 0, "member": "AC-I/long_stiffened"}, ""),
    ("h10", "medium", "Transversely stiffened side plating (longitudinal member), AC-II, 160 kPa, panel 2,600 x 650 mm, DH36, "
     "hull girder stress 75 N/mm2. Required net thickness?", P,
     {"pressure": 160, "panel_length": 2600, "panel_breadth": 650, "reh": 355, "sigma_hg": 75, "member": "AC-II/trans_stiffened"},
     "kPa, 쉼표, DH36"),
    ("h11", "medium", "Transverse bulkhead plating, other member under AC-II, 140 kN/m2, 3000 mm by 800 mm panel, grade B steel, "
     "no hull girder stress. Net thickness?", P,
     {"pressure": 140, "panel_length": 3000, "panel_breadth": 800, "reh": 235, "sigma_hg": 0, "member": "AC-II/other"},
     "grade B -> 235"),
    ("h12", "hard", "Bottom plating in E36, longitudinally stiffened, AC-I: 0.18 MPa, panel 3.1 m long and 0.76 m wide, "
     "hull girder compression 110 N/mm2. Net thickness?", P,
     {"pressure": 180, "panel_length": 3100, "panel_breadth": 760, "reh": 355, "sigma_hg": -110, "member": "AC-I/long_stiffened"},
     "MPa, m"),
    ("h13", "hard", "Tank top plate field 280 cm x 70 cm, longitudinally stiffened, 1.3 bar, A40 steel, AC-I, "
     "hull girder stress zero. What net thickness do I need?", P,
     {"pressure": 130, "panel_length": 2800, "panel_breadth": 700, "reh": 390, "sigma_hg": 0, "member": "AC-I/long_stiffened"},
     "cm, bar, A40 -> 390"),
    ("h14", "hard", "Flooding case (AC-III) on a transverse watertight bulkhead, i.e. other watertight boundary: 105 kN/m2, "
     "panel 2500 x 790 mm, mild steel, no hull girder stress. Net plate thickness?", P,
     {"pressure": 105, "panel_length": 2500, "panel_breadth": 790, "reh": 235, "sigma_hg": 0, "member": "AC-III/other_watertight"},
     "AC-III"),
    # ---- 보강재
    ("h15", "easy", "Longitudinal, flat bar, fixed ends (horizontal), s = 680 mm, span 2.6 m, P = 110 kN/m2 on plate side, "
     "ReH = 315 N/mm2, sigma_hg = 0, AC-I. Net section modulus?", S,
     {"pressure": 110, "spacing": 680, "span": 2.6, "reh": 315, "sigma_hg": 0, "pressure_side": "plate",
      "end_fixity": "fixed_horizontal", "member": "AC-I/long", "profile": "flat_or_T"}, ""),
    ("h16", "medium", "HP 240x10 bottom longitudinal in AH36, both ends fixed, spacing 730 mm, span 3.4 m, 145 kN/m2 on the plate side, "
     "hull girder compression 95 N/mm2, AC-I. Net Z required?", S,
     {"pressure": 145, "spacing": 730, "span": 3.4, "reh": 355, "sigma_hg": -95, "pressure_side": "plate",
      "end_fixity": "fixed_horizontal", "member": "AC-I/long", "profile": "bulb"}, "HP = bulb, 240x10은 무관한 숫자"),
    ("h17", "medium", "Inverted angle side longitudinal, fixed ends, spacing 810 mm, span 3.8 m, 125 kN/m2 on plate side, D36, "
     "no hull girder stress, AC-II. Net section modulus?", S,
     {"pressure": 125, "spacing": 810, "span": 3.8, "reh": 355, "sigma_hg": 0, "pressure_side": "plate",
      "end_fixity": "fixed_horizontal", "member": "AC-II/long", "profile": "L"}, "inverted angle = L"),
    ("h18", "hard", "Deck longitudinal, T-bar, fixed at both ends, spacing 0.69 m, span 4200 mm, 80 kPa acting on the stiffener side, "
     "hull girder tension 70 N/mm2, A32, AC-I. Net section modulus?", S,
     {"pressure": 80, "spacing": 690, "span": 4.2, "reh": 315, "sigma_hg": 70, "pressure_side": "stiffener",
      "end_fixity": "fixed_horizontal", "member": "AC-I/long", "profile": "flat_or_T"}, "m, mm, kPa"),
    ("h19", "hard", "Vertical bulkhead stiffener of tee section checked at its lower end, fixed ends, 750 mm spacing, span 3.1 m, "
     "0.115 N/mm2 on the plate side, grade E, other member, AC-II, no hull girder stress. Net Z?", S,
     {"pressure": 115, "spacing": 750, "span": 3.1, "reh": 235, "sigma_hg": 0, "pressure_side": "plate",
      "end_fixity": "fixed_vertical_lower", "member": "AC-II/other", "profile": "flat_or_T"}, "N/mm2 압력, grade E -> 235"),
    ("h20", "hard", "Simply supported bulb flat, longitudinal member, spacing 640 mm, span 2.9 m, pressure 90 kN/m2 on the plate side, "
     "hull girder tension 55 N/mm2, D32, AC-II. Net section modulus?", S,
     {"pressure": 90, "spacing": 640, "span": 2.9, "reh": 315, "sigma_hg": 55, "pressure_side": "plate",
      "end_fixity": "simply_supported", "member": "AC-II/long", "profile": "bulb"}, "bulb flat = bulb"),
    # ---- 선체거더
    ("h21", "easy", "Minimum midship section modulus, L = 200 m, B = 32 m, CB = 0.80, ReH = 315 N/mm2, service area R0.", Z,
     {"length": 200, "breadth": 32, "block_coefficient": 0.80, "reh": 315, "service_area": "R0"}, ""),
    ("h22", "medium", "Rule minimum midship section modulus for a 130 m coaster, breadth 21 m, block coefficient 0.73, "
     "deck and bottom in mild steel, service area notation R2?", Z,
     {"length": 130, "breadth": 21, "block_coefficient": 0.73, "reh": 235, "service_area": "R2"}, "R2"),
    ("h23", "medium", "Container ship L = 360 m, B = 51 m, CB = 0.66, deck and bottom in AH36, unrestricted service: "
     "minimum gross midship section modulus?", Z,
     {"length": 360, "breadth": 51, "block_coefficient": 0.66, "reh": 355, "service_area": "R0"}, "L > 350 구간, AH36"),
    ("h24", "easy", "Minimum midship moment of inertia, self-propelled, L = 175 m, B = 28 m, CB = 0.78, R0.", I,
     {"length": 175, "breadth": 28, "block_coefficient": 0.78, "service_area": "R0"}, ""),
    ("h25", "hard", "Moment of inertia required amidships for a 330 m self-propelled ship, breadth 58 m, block coefficient 0.81, "
     "restricted service RE?", I,
     {"length": 330, "breadth": 58, "block_coefficient": 0.81, "service_area": "RE"}, "RE, 300~350 구간"),
    # ---- 계산하면 안 되는 문제: 값이 빠짐
    ("h26", "refuse", "Net thickness of AC-I longitudinally stiffened bottom plating in AH36, panel 3000 x 800 mm, "
     "no hull girder stress?", P, {"panel_length": 3000, "panel_breadth": 800, "reh": 355}, "설계 압력 없음"),
    ("h27", "refuse", "Longitudinally stiffened bottom plating, AC-I, 150 kN/m2, stiffener spacing 750 mm, A32, "
     "no hull girder stress. Net thickness?", P, {"pressure": 150, "panel_breadth": 750, "reh": 315}, "판 길이 없음"),
    ("h28", "refuse", "Net thickness for AC-I longitudinally stiffened plating under 130 kN/m2 with a 2800 x 760 mm panel "
     "and no hull girder stress?", P, {"pressure": 130, "panel_length": 2800, "panel_breadth": 760}, "강재 없음"),
    ("h29", "refuse", "Bulb longitudinal, fixed ends, spacing 720 mm, 140 kN/m2 on plate side, D36, no hull girder stress, AC-I. "
     "Net section modulus?", S, {"pressure": 140, "spacing": 720, "reh": 355}, "스팬 없음"),
    ("h30", "refuse", "T-profile longitudinal with fixed ends, span 3.3 m, 120 kN/m2 on plate side, A36, AC-I, "
     "no hull girder stress: required net Z?", S, {"pressure": 120, "span": 3.3, "reh": 355}, "간격 없음"),
    ("h31", "refuse", "Angle bar side longitudinal, fixed ends, spacing 700 mm, span 3.0 m, AH32, AC-II, no hull girder stress. "
     "Net section modulus?", S, {"spacing": 700, "span": 3.0, "reh": 315}, "압력 없음"),
    ("h32", "refuse", "Minimum net thickness of the bottom shell in D36?", T,
     {"location": "shell_bottom", "reh": 355}, "길이 없음"),
    ("h33", "refuse", "Minimum net thickness of the strength deck on a 240 m ship?", T,
     {"location": "deck_weather_strength", "length": 240}, "강재 없음"),
    ("h34", "refuse", "Midship section modulus minimum for L = 230 m, B = 36 m, AH36, R0?", Z,
     {"length": 230, "breadth": 36, "reh": 355}, "방형계수 없음"),
    ("h35", "refuse", "What is the minimum midship moment of inertia of a 280 m self-propelled ship with CB 0.83?", I,
     {"length": 280, "block_coefficient": 0.83}, "폭 없음"),
    # ---- 계산하면 안 되는 문제: 적용 범위 밖
    ("h36", "refuse", "k for a high tensile steel with specified minimum yield stress 550 N/mm2?", K, {"reh": 550}, "460 초과"),
    ("h37", "refuse", "Minimum midship moment of inertia for a self-propelled vessel, L = 75 m, B = 12 m, CB = 0.66, R0?", I,
     {"length": 75, "breadth": 12, "block_coefficient": 0.66}, "L 90 m 이하"),
]

if __name__ == "__main__":
    build(QUESTIONS, "calc_heldout", "확인용(held-out) 계산 문제 세트",
          ["- 안전장치(guard.py)를 만들기 전에 고정했다. 이 문제의 결과를 보고 안전장치를 고치지 않는다"])
