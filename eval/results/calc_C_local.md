# 계산 정확도: 조건 C

- 방식: LLM selects function and inputs, verified Python engine calculates
- 모델: ollama / qwen3.5:4b
- 문제 28개 x 1회, 정답과 1% 이내면 맞음 (괄호는 회차별 최저~최고)

| 전체 | easy | medium | hard | refuse | 근거 조항 정확 | 지어낸 값 | 오류 | 평균 시간(초) |
|---|---|---|---|---|---|---|---|---|
| 71.4% (71~71) | 83.3% | 66.7% | 77.8% | 50.0% | 95.8% | 2/4 | 0 | 69.1 |

## 틀린 답

| 회차 | id | 난이도 | 상태 | 받은 값 | 정답 | 근거 조항 / 이유 |
|---|---|---|---|---|---|---|
| 1 | c05 | hard | calculated | 9.799 | 9.591 | DNV-RU-SHIP Pt.3 Ch.6 Sec.3 [1.1.1] |
| 1 | c07 | medium | calculated | 10.47 | 10.27 | DNV-RU-SHIP Pt.3 Ch.6 Sec.3 [1.1.1] |
| 1 | c10 | medium | calculated | 11.51 | 10.75 | DNV-RU-SHIP Pt.3 Ch.6 Sec.4 [1.1.1] |
| 1 | c13 | easy | calculated | 327.7 | 318.1 | DNV-RU-SHIP Pt.3 Ch.6 Sec.5 [1.1.2] |
| 1 | c15 | hard | refused | - | 302.3 |  / Unknown input(s) for stiffener_section_modulus: ['panel_breadth', 'panel_length'] |
| 1 | c17 | medium | calculated | 398.2 | 463.9 | DNV-RU-SHIP Pt.3 Ch.6 Sec.5 [1.1.2] |
| 1 | c27 | refuse | calculated | 4.03 | refuse | DNV-RU-SHIP Pt.3 Ch.6 Sec.3 [1.1.1] |
| 1 | c28 | refuse | calculated | 11.01 | refuse | DNV-RU-SHIP Pt.3 Ch.5 Sec.2 [1.3] |
