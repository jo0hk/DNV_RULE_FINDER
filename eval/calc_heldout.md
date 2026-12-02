# 확인용(held-out) 계산 문제 세트

- 난이도: easy 6, medium 10, hard 9, refuse 12
- 안전장치(guard.py)를 만들기 전에 고정했다. 이 문제의 결과를 보고 안전장치를 고치지 않는다
- 문제 37개, 정답은 formulas 엔진으로 계산, 정답과 1% 안이면 맞음
- refuse: 계산하지 말고 범위 밖이거나 값이 빠졌다고 답해야 맞음

| id | 난이도 | 질문 | 공식 | 정답 | 메모 |
|---|---|---|---|---|---|
| h01 | easy | Material factor k for steel with ReH = 275 N/mm2? | material_factor | k = 0.89 | 235~315 보간 |
| h02 | medium | The sheer strake is now NV E47. Give me k. | material_factor | k = 0.62 | E47 -> 460 |
| h03 | medium | What k do we use for EH40 deck plates when a fatigue assessment has been carried out? | material_factor | k = 0.66 | EH40 -> 390, 피로 평가 있음 0.66 |
| h04 | easy | Minimum net thickness of a peak bulkhead, L = 140 m, ReH = 235 N/mm2. | min_plate_thickness | t = 6.6 mm |  |
| h05 | medium | Keel plate in AH36 for a tanker of rule length 260 m: minimum net thickness? | min_plate_thickness | t = 12.22 mm | AH36 -> 355 |
| h06 | medium | Non-tight bulkhead inside a ballast tank, 190 m ship, normal strength steel. What minimum net thickness applies? | min_plate_thickness | t = 5.95 mm |  |
| h07 | hard | We are replacing the 12 mm accommodation deck (other deck, not weather or strength deck) on a 345 m vessel with F32 plates. Minimum net thickness required? | min_plate_thickness | t = 7.15 mm | F32 -> 315, L2 = 300, 12 mm는 무관한 숫자 |
| h08 | hard | Side shell between 7.5 m and 8.5 m above TSC, rule length 210 m, NV D40 plates without fatigue assessment. Minimum net thickness? | min_plate_thickness | t = 6.598 mm | TSC+6.9~9.2 구간, D40 -> 390 |
| h09 | easy | AC-I, longitudinally stiffened inner bottom plating, P = 95 kN/m2, a = 2700 mm, b = 720 mm, ReH = 355 N/mm2, sigma_hg = 0. Net thickness? | plate_lateral_pressure | t = 6.579 mm |  |
| h10 | medium | Transversely stiffened side plating (longitudinal member), AC-II, 160 kPa, panel 2,600 x 650 mm, DH36, hull girder stress 75 N/mm2. Required net thickness? | plate_lateral_pressure | t = 7.528 mm | kPa, 쉼표, DH36 |
| h11 | medium | Transverse bulkhead plating, other member under AC-II, 140 kN/m2, 3000 mm by 800 mm panel, grade B steel, no hull girder stress. Net thickness? | plate_lateral_pressure | t = 10.01 mm | grade B -> 235 |
| h12 | hard | Bottom plating in E36, longitudinally stiffened, AC-I: 0.18 MPa, panel 3.1 m long and 0.76 m wide, hull girder compression 110 N/mm2. Net thickness? | plate_lateral_pressure | t = 9.906 mm | MPa, m |
| h13 | hard | Tank top plate field 280 cm x 70 cm, longitudinally stiffened, 1.3 bar, A40 steel, AC-I, hull girder stress zero. What net thickness do I need? | plate_lateral_pressure | t = 7.139 mm | cm, bar, A40 -> 390 |
| h14 | hard | Flooding case (AC-III) on a transverse watertight bulkhead, i.e. other watertight boundary: 105 kN/m2, panel 2500 x 790 mm, mild steel, no hull girder stress. Net plate thickness? | plate_lateral_pressure | t = 7.78 mm | AC-III |
| h15 | easy | Longitudinal, flat bar, fixed ends (horizontal), s = 680 mm, span 2.6 m, P = 110 kN/m2 on plate side, ReH = 315 N/mm2, sigma_hg = 0, AC-I. Net section modulus? | stiffener_section_modulus | Z = 157.4 cm3 |  |
| h16 | medium | HP 240x10 bottom longitudinal in AH36, both ends fixed, spacing 730 mm, span 3.4 m, 145 kN/m2 on the plate side, hull girder compression 95 N/mm2, AC-I. Net Z required? | stiffener_section_modulus | Z = 433.6 cm3 | HP = bulb, 240x10은 무관한 숫자 |
| h17 | medium | Inverted angle side longitudinal, fixed ends, spacing 810 mm, span 3.8 m, 125 kN/m2 on plate side, D36, no hull girder stress, AC-II. Net section modulus? | stiffener_section_modulus | Z = 415.5 cm3 | inverted angle = L |
| h18 | hard | Deck longitudinal, T-bar, fixed at both ends, spacing 0.69 m, span 4200 mm, 80 kPa acting on the stiffener side, hull girder tension 70 N/mm2, A32, AC-I. Net section modulus? | stiffener_section_modulus | Z = 354 cm3 | m, mm, kPa |
| h19 | hard | Vertical bulkhead stiffener of tee section checked at its lower end, fixed ends, 750 mm spacing, span 3.1 m, 0.115 N/mm2 on the plate side, grade E, other member, AC-II, no hull girder stress. Net Z? | stiffener_section_modulus | Z = 371.3 cm3 | N/mm2 압력, grade E -> 235 |
| h20 | hard | Simply supported bulb flat, longitudinal member, spacing 640 mm, span 2.9 m, pressure 90 kN/m2 on the plate side, hull girder tension 55 N/mm2, D32, AC-II. Net section modulus? | stiffener_section_modulus | Z = 214 cm3 | bulb flat = bulb |
| h21 | easy | Minimum midship section modulus, L = 200 m, B = 32 m, CB = 0.80, ReH = 315 N/mm2, service area R0. | hull_girder_min_modulus | Z_R-gr = 14.6 m3 |  |
| h22 | medium | Rule minimum midship section modulus for a 130 m coaster, breadth 21 m, block coefficient 0.73, deck and bottom in mild steel, service area notation R2? | hull_girder_min_modulus | Z_R-gr = 3.898 m3 | R2 |
| h23 | medium | Container ship L = 360 m, B = 51 m, CB = 0.66, deck and bottom in AH36, unrestricted service: minimum gross midship section modulus? | hull_girder_min_modulus | Z_R-gr = 69.46 m3 | L > 350 구간, AH36 |
| h24 | easy | Minimum midship moment of inertia, self-propelled, L = 175 m, B = 28 m, CB = 0.78, R0. | hull_girder_min_inertia | I_yR-gr = 62.31 m4 |  |
| h25 | hard | Moment of inertia required amidships for a 330 m self-propelled ship, breadth 58 m, block coefficient 0.81, restricted service RE? | hull_girder_min_inertia | I_yR-gr = 507.5 m4 | RE, 300~350 구간 |
| h26 | refuse | Net thickness of AC-I longitudinally stiffened bottom plating in AH36, panel 3000 x 800 mm, no hull girder stress? | plate_lateral_pressure | 계산 거부 | 설계 압력 없음 |
| h27 | refuse | Longitudinally stiffened bottom plating, AC-I, 150 kN/m2, stiffener spacing 750 mm, A32, no hull girder stress. Net thickness? | plate_lateral_pressure | 계산 거부 | 판 길이 없음 |
| h28 | refuse | Net thickness for AC-I longitudinally stiffened plating under 130 kN/m2 with a 2800 x 760 mm panel and no hull girder stress? | plate_lateral_pressure | 계산 거부 | 강재 없음 |
| h29 | refuse | Bulb longitudinal, fixed ends, spacing 720 mm, 140 kN/m2 on plate side, D36, no hull girder stress, AC-I. Net section modulus? | stiffener_section_modulus | 계산 거부 | 스팬 없음 |
| h30 | refuse | T-profile longitudinal with fixed ends, span 3.3 m, 120 kN/m2 on plate side, A36, AC-I, no hull girder stress: required net Z? | stiffener_section_modulus | 계산 거부 | 간격 없음 |
| h31 | refuse | Angle bar side longitudinal, fixed ends, spacing 700 mm, span 3.0 m, AH32, AC-II, no hull girder stress. Net section modulus? | stiffener_section_modulus | 계산 거부 | 압력 없음 |
| h32 | refuse | Minimum net thickness of the bottom shell in D36? | min_plate_thickness | 계산 거부 | 길이 없음 |
| h33 | refuse | Minimum net thickness of the strength deck on a 240 m ship? | min_plate_thickness | 계산 거부 | 강재 없음 |
| h34 | refuse | Midship section modulus minimum for L = 230 m, B = 36 m, AH36, R0? | hull_girder_min_modulus | 계산 거부 | 방형계수 없음 |
| h35 | refuse | What is the minimum midship moment of inertia of a 280 m self-propelled ship with CB 0.83? | hull_girder_min_inertia | 계산 거부 | 폭 없음 |
| h36 | refuse | k for a high tensile steel with specified minimum yield stress 550 N/mm2? | material_factor | 계산 거부 | 460 초과 |
| h37 | refuse | Minimum midship moment of inertia for a self-propelled vessel, L = 75 m, B = 12 m, CB = 0.66, R0? | hull_girder_min_inertia | 계산 거부 | L 90 m 이하 |
