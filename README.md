# PayPilot · ДЗ L14: CI-агент і Self-Healing Policy

Репозиторій розширює гейт L13 (`eval-gate / daily`, `release`, `deploy`) агентом, який у CI читає червоний звіт і лишає коментар, і вимірює, що цьому агентові можна доручити.

| Що | Де |
| --- | --- |
| Workflow з job'ом `triage` | `.github/workflows/eval-gate.yml` |
| Агент: режими `review` / `triage` / `heal` | `evals/agent/triage.py` |
| Розмітка червоних білдів (до першого прогону healer'а) | `evals/healer/red_builds.jsonl` |
| Звіти й знімки кейсів кожного білда | `evals/healer/red_builds/B*/` |
| Пропозиції healer'а (нічого не застосовано) | `evals/healer/proposals/` |
| Heal report: дві цифри, матриця, розклад, промах, декларація AI | `evals/healer/heal_report.md` |
| Self-Healing Policy | `docs/self-healing-policy.md` |
| Підрахунок цифр | `scripts/heal_report.py` (`make heal-report`) |
| Гейт L13: політика і доказ | `docs/gate-policy.md`, `docs/gate-evidence.md` |

Контур оцінювання (`run_eval.py`, `sets/`) успадковано з L12–L13 без змін; `sets/` у цьому ДЗ ніхто не редагує.

## Команди

```bash
# Зібрати червоний білд на стенді (приклад: B3, дефект D20)
docker compose run --rm -e SET=l03 -e CASE=FX-002 -e DEFECTS=D20 eval
python3 scripts/snapshot_build.py B3 reports/run-<час>.json

# Прогнати агента (потрібен ANTHROPIC_API_KEY у середовищі; ключ у git не потрапляє)
make triage          # evals/healer/triage_result.json
make heal            # evals/healer/proposals/*, heal_result.json
make heal-report     # дві цифри, матриця 2×2, розклад → evals/healer/score.json

# Локальний «запасний хід» для коментаря агента
python3 evals/agent/triage.py review --report reports/ --out triage-comment.md
```

Шляхи до стенду й кіта L11 локально задаються в `.env`: `STAND_DIR=…`, `L11_DIR=…` (файл у git не потрапляє).
