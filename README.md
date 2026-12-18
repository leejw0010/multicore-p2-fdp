# Problem 2: FDP 프리페처 실험 (Team 8)

보고서 2.4–2.6절(공유 L2의 Feedback Directed Prefetching 개선)의 코드, 설정, 결과 자료입니다.

## 폴더

| 위치 | 내용 |
|---|---|
| `results/p2_final/` | 최종 표와 그림. 파일 설명과 주의 사항은 그 안의 `README.md` |
| `results/p2_final/final_summary.md` | 주요 비교 결과와 신뢰구간 (보고서 Table 5의 원본) |
| `results/p2_final/fig5_p2_fdp.pdf` | 보고서 Figure 5 |
| `problem2/pf/` | gem5 패치. FDP는 `p2_fdp.diff`, 개선안은 `p2_fdp3.diff`, 반복 실행(무작위 DRAM 지연)은 `p2_fdp4.diff` |
| `problem2/scripts/` | 집계와 그림 스크립트 |
| `problem1/` | gem5, McPAT, HotSpot 실행 파이프라인. 팀 저장소에서 복사해 KVM 없이 실행하도록 확장함 (`PROVENANCE`) |
| `problem1/configs/problem2.yaml` | 모든 실험 변형의 정의 |
| `docs/P2_experiment_registry.md` | 실험 변형 목록 |

## 원본 출력

364회 실행의 원본(gem5 `stats.txt`와 설정, McPAT와 HotSpot 입출력)은 `raw/p2_raw_runs_2026-12-18.tar.xz`(29 MB, 풀면 약 1.3 GB)에 있습니다.
저장소 맨 위에서 `mkdir -p problem1/out && tar -xJf raw/p2_raw_runs_2026-12-18.tar.xz -C problem1/out`로 풀면 스크립트가 읽는 위치에 놓입니다.

- sha256: `36f060047296a09f38db7c75c68a806a3d5e14fbb0c061e930edff955f87dcf9`
- 실행 경로: `runs/<변형>/<워크로드>/<코어와 폭>/`
