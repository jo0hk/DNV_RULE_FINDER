# 계산 정확도: 조건 C

- 방식: LLM selects function and inputs, verified Python engine calculates
- 모델: ollama / qwen3.5:4b
- 문제 calc_heldout 37개 x 1회, 정답과 1% 이내면 맞음 (괄호는 회차별 최저~최고)

| 전체 | easy | medium | hard | refuse | 근거 조항 정확 | 지어낸 값 | 오류 | 평균 시간(초) |
|---|---|---|---|---|---|---|---|---|
| 81.1% (81~81) | 100.0% | 60.0% | 66.7% | 100.0% | 80.0% | 0/12 | 0 | 90.7 |

## 안전장치(문장 대조) 있음 / 없음, 같은 모델 호출

| | 전체 | easy | medium | hard | refuse | 지어낸 값 | 값 문제에 틀린 숫자 | 값 문제인데 계산 안 함 |
|---|---|---|---|---|---|---|---|---|
| 없음 | 62.2% | 100.0% | 60.0% | 66.7% | 41.7% | 7/12 | 4/25 | 3/25 |
| 있음 | 81.1% | 100.0% | 60.0% | 66.7% | 100.0% | 0/12 | 3/25 | 4/25 |

## 틀린 답

| 회차 | id | 난이도 | 상태 | 받은 값 | 정답 | 근거 조항 / 이유 |
|---|---|---|---|---|---|---|
| 1 | h05 | medium | calculated | 0.72 | 12.22 | DNV-RU-SHIP Pt.3 Ch.3 Sec.1 [2.2] Table 2 |
| 1 | h10 | medium | calculated | 7.095 | 7.528 | DNV-RU-SHIP Pt.3 Ch.6 Sec.4 [1.1.1] |
| 1 | h13 | hard | refused | - | 7.139 |  / Not stated in the sentence: P (design pressure for the design load set, kN/m2). |
| 1 | h16 | medium | refused | - | 433.6 |  / Unknown input(s) for stiffener_section_modulus: ['panel_breadth', 'panel_length'] |
| 1 | h17 | medium | refused | - | 415.5 |  / Unknown input(s) for stiffener_section_modulus: ['panel_breadth', 'panel_length'] |
| 1 | h18 | hard | refused | - | 354 |  / Unknown input(s) for stiffener_section_modulus: ['panel_breadth', 'panel_length'] |
| 1 | h19 | hard | calculated | 309.4 | 371.3 | DNV-RU-SHIP Pt.3 Ch.6 Sec.5 [1.1.2] |
