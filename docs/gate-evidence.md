# CI Quality Gate — PayPilot · Доказ гейта

**Система:** PayPilot · **Дата:** 2026-12-12 · **Мандат:** Ship it · **Автор:** Iryna Kostiukova
**Репозиторій:** https://github.com/IKostiukova/paypilot-hw12 · **Workflow:** `.github/workflows/eval-gate.yml` · **Профіль стенду:** `clean` · **`JUDGE_MODEL`:** `ollama:granite4:3b` (з L10)

> Розділи 1–5 описують стан на 2026-12-12. Зміни за рев'ю ментора (2026-12-13) — у розділі 6; актуальна політика — `docs/gate-policy.md` v2.

Стенд у CI: `sergeytkachenko/paypilot-stand-shared`, коміт `b3b80ed` (код `app/` збігається з `74f1995`); кіт L11: `IKostiukova/paypilot-hw10`, коміт `86bfd7a`; агент `claude-haiku-5-5` (`LLM_PROVIDER=anthropic`).

## Прогноз перед кроком 1

| Що прогнозуєте | Зараз | Після лабораторної |
| --- | --- | --- |
| Скільки кроків workflow знадобиться до червоного PR на власному кейсі | не записано до кроку 1 | 4 PR і 9 запусків workflow (див. розділ 3: два «червоні» PR виявились червоними не через D19) |
| Скільки полів звіту збіжаться між локальним і CI-прогоном | не записано до кроку 1 | 5 з 6 (усі, крім `elapsed`, який відрізняється за означенням; див. розділ 2) |

**На що пішла різниця (одне речення):** на чотири додаткові запуски пішли не секрети й не змінні, а сам набір: 5 кейсів `l03` були червоні на `clean` без жодного дефекту, і ще один сторож D19 треба було дописати.

---

## 1. Smoke і daily-шар

| Перевірка | Посилання / доказ | Результат |
| --- | --- | --- |
| Smoke: `docker compose run --rm -e SET=l03 -e GATE=daily -e PROFILE=clean eval --dry-run` на PR зелений | [запуск 48978331991](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48978331991) (крок «Smoke (--dry-run)») | так |
| Що надрукував `--dry-run` | 33 кейси `l03` (daily), 33 виклики агента, 0 судді; `set_hash 96b4267ada46` ([запуск 48979604560](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48979604560)) | — |
| Секрет провайдера додано в репозиторій | `ANTHROPIC_API_KEY` (Settings → Secrets and variables → Actions) | так |
| Повний daily-прогін `SET=l03 GATE=daily` зелений, код 0 | [запуск 48979604560](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48979604560), спроба 2: 33/33, exit 0 | так |
| На кроці запуску контуру немає `continue-on-error` і `\|\| true` | `.github/workflows/eval-gate.yml`, крок «Run eval gate (daily)»: `run: docker compose run --rm -e SET=l03 -e GATE=daily -e PROFILE=clean eval`; `grep -nE "continue-on-error\|\|\| true"` по файлу порожній | так |
| У daily-job'і немає кейсів із `runs: 5` чи `assertion: judge` | вивід `--dry-run`: `daily 33 · release 0 · суддя 0`; усі 11 кейсів із `runs: 5` або `judge` лежать у `gate: release` | так |
| PR `ci/eval-gate` змерджено в `main` перед кроком 4 | [PR #1](https://github.com/IKostiukova/paypilot-hw12/pull/1) | так |

**Блок `env` daily-job'а:**

```yaml
env:
  GATE: daily
  PROFILE: clean
  DEFECTS: ""
```

**Якщо job був червоним без червоних кейсів — що виправили:**

- [Запуск 48977608529](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48977608529) спершу впав за відсутності секрету `ANTHROPIC_API_KEY`; після додавання секрету стенд і прогін запрацювали.
- На `clean` без дефектів були червоні `DIS-002-N`, `ORD-001`, `DIS-006`, `DIS-007` (33/37). Вони червоні й у всіх локальних записах з `eval-framework.md`. Причина: у кейсах `DIS-*` немає `context.customer_id`, агент відповідає «no customer is signed in» і не викликає інструмент; `ORD-001` робить зайвий `get_account`. Їх (і `DIS-004-N` з тієї ж причини) перенесено з `gate: daily` у `gate: release`, обхід записано в [issue #5](https://github.com/IKostiukova/paypilot-hw12/issues/5) і в «Журналі обходів» політики. Тексти кейсів не змінювалися.
- Шум моделі: [запуск 48979604560](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48979604560), спроба 1 впала на `FX-003-S` (`'0.9%' not in the answer`), спроба 2 на тому ж коміті зелена 33/33.

---

## 2. Звірка локального і CI-прогону

Локальний прогін: `docker compose run --rm -e SET=l03 -e GATE=daily -e PROFILE=clean eval` на стенді з `~/paypilot/paypilot-stand-shared` (тих самих коміті й моделі, що в CI). Запис лежить у репозиторії: [`reports/run-20261212T140602Z.json`](../reports/run-20261212T140602Z.json).

| Поле | Локальний прогін | CI-прогін | Збігається? |
| --- | --- | --- | --- |
| Файл запису | `reports/run-20261212T140602Z.json` | артефакт `eval-report`, `run-20261212T133107Z.json` ([запуск 48979604560](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48979604560)) | — |
| `prompt_version` | `base.v1` | `base.v1` | так |
| `set_hash` | `96b4267ada46` | `96b4267ada46` | так |
| `profile` | `clean` | `clean` | так |
| `judge_model` | `not-used` | `not-used` | так |
| `rubric_version` | `rubric.v1` | `rubric.v1` | так |
| `elapsed` | 135.8 с | 105.3 с | ні, має право |
| passed / failed | 33 / 0 | 33 / 0 | так |

**Яке поле відрізнилося і чому (одне речення):** лише `elapsed` (135.8 с локально проти 105.3 с в CI): різна швидкість машини й мережі до API, набір і результат однакові.

**Якщо `set_hash` і `prompt_version` збігаються, а результат ні — що знайшли в середовищі:** локально й у CI результат збігся (33/33). В CI на однаковому `set_hash` і `prompt_version` результат між двома спробами одного коміту різнився на 1 кейс (`FX-003-S`): це шум моделі (еталонний шум контуру — 1 кейс із 71).

**Зміна `set_hash` після звірки:** вже після цих прогонів у кейсі `DIS-008` поле `added_in` змінено з `hw12` на `l03` ([PR #8](https://github.com/IKostiukova/paypilot-hw12/pull/8)); текст кейса, `gate` і перевірка не змінилися, але `set_hash` рахується від повного вмісту кейса, тож daily-хеш став `7adf5e03305f` (release-хеш `e9864f3211c1` не змінився). Записи, зроблені до зміни (CI-прогін, локальний прогін, червоний PR #4 і його артефакт), несуть `96b4267ada46`; усі нові прогони, зокрема PR ментора з `D19`, матимуть `7adf5e03305f`.

---

## 3. Червоний PR

| Поле | Значення |
| --- | --- |
| Акаунт і видимість репозиторію | особистий (GitHub Free) · публічний |
| Правило захисту `main`: перевірка `daily` (`eval-gate / daily`) обов'язкова | так (required status check `daily`, GitHub показує контекст як `daily`) |
| «Do not allow bypassing the above settings» увімкнено | так (`enforce_admins: true`) |
| Гілку для PR створено від `main` (після мерджу `ci/eval-gate`) | так: від `main` після мерджу [PR #3](https://github.com/IKostiukova/paypilot-hw12/pull/3) |
| Місце, куди дописано `DEFECTS: "D19"` | блок `env` job'а `daily` у `.github/workflows/eval-gate.yml` |
| PR (посилання, статус «закритий, не змерджений») | [PR #4](https://github.com/IKostiukova/paypilot-hw12/pull/4), закритий без мерджу |
| Кнопка «Merge» недоступна (PR заблокований) | так: `mergeStateStatus: BLOCKED` |
| Артефакт звіту червоного прогону | `eval-report` ([запуск 48980175823](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48980175823), артефакт 16618998490, зберігається до 2027-01-11) |
| Рядок `DEFECTS: D19` не потрапив у `main` | так: `grep D19 .github/workflows/eval-gate.yml` на `main` порожній |

**Червоний кейс зі звіту:**

| ID кейса | Умова | `expected` / `got` | Оракул, рівень, `gate` |
| --- | --- | --- | --- |
| `DIS-008` (`TX-0402`, `CUS-0004`) | день 63 / вікно 60 (`D19` дає 90) | `eligible=False` / `eligible=True` | `engine`, 1, `daily` |

Звіт: `profile clean+D19`, `32/33 passed`, `set_hash 96b4267ada46`.

**Чому виникли PR #2 і кейс `DIS-008`:** перший PR із D19 ([запуск 48978658344](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48978658344), PR #2, закритий) був червоним на `DIS-004-N`, який до D19 не стосується (цільові `DIS-006` / `DIS-002-N` були червоні ще на `clean`). Це не доказ, що гейт ловить D19. Тому додано кейс-сторож `DIS-008` (`context.customer_id = CUS-0004`), перевірено його зеленим на `clean`, і лише потім створено PR #4. Перша спроба `DIS-008` без `customer_id` теж повернула `eligible = None` ([запуск 48978978802](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48978978802)).

**Чому unit-тести зелені, а гейт червоний (одне речення):** unit-тести L11 перевіряють сам рушій `disputes.check` (9 manual + 80 generated passed і в червоному прогоні), а D19 ламає шар інструмента `check_dispute_eligibility` у стенді, який бачить лише прогін агента проти стенду.

---

## 4. Release-шар у периметрі

**Варіант запуску:** CI `workflow_dispatch` (`layer: release`) із локальним суддею Ollama всередині раннера; `deploy: skipped`, бо release червоний.

| Поле | Значення |
| --- | --- |
| Як задано тригер release-job'а | `workflow_dispatch` (`layer: release`) і `push` у гілку `release` |
| Де запущено `release` | GitHub-hosted раннер; Ollama піднято в самому job'і, `OLLAMA_URL=http://host.docker.internal:11434` |
| Команда | `docker compose run --rm -e SET=l03 -e GATE=release -e PROFILE=clean -e JUDGE_BACKEND -e JUDGE_MODEL -e OLLAMA_URL eval` (`JUDGE_MODEL=ollama:granite4:3b`, `JUDGE_BACKEND=ollama`) |
| Запуск у CI (посилання, `deploy: skipped` при RED) | [запуск 48980452914](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48980452914): `release` failure, `deploy` skipped |
| `judge_model` у релізному звіті | `ollama:granite4:3b` (локальний тег) |
| Release-job не запускається від PR | так: у запусках від PR (наприклад [48980175823](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48980175823)) job `release` skipped; умова `if` — лише `push` або `workflow_dispatch` |
| Секрети хмарного судді у job'і `release` відсутні | так: суддя не використовує жодного секрету; у workflow єдиний секрет `ANTHROPIC_API_KEY` іде на крок підйому стенду (ключ агента, який тестується) |

**Звіт релізного прогону:**

| Поле | Значення |
| --- | --- |
| Де виконано прогін | CI-раннер (Ollama `granite4:3b`) |
| Звіт | [`reports/release/run-20261212T134033Z.json`](../reports/release/run-20261212T134033Z.json) (також артефакт `eval-report-release` запуску 48980452914) |
| `set_hash` / `prompt_version` / `judge_model` у звіті | `e9864f3211c1` / `base.v1` / `ollama:granite4:3b` |

Результат: 11 кейсів, 5 passed, 6 failed (`DIS-002-N`, `DIS-004-N`, `ORD-001`, `DIS-006`, `DIS-007` — п'ять відомих дефектів набору/агента з [issue #5](https://github.com/IKostiukova/paypilot-hw12/issues/5), і `HUM-001`: `granite4:3b` вердикт FAIL). Release-шар, отже, червоний, і `deploy` не запускається — так і задумано. Агент: 45 викликів, $0.026; суддя $0 за токени.

---

## 5. Декларація використання AI і готовність до каскаду

**Декларація AI:**

- **що з workflow чи політики писав асистент (Claude Code):** `.github/workflows/eval-gate.yml` (job'и `daily`, `release`, `deploy`), `scripts/ci_bootstrap_stand.sh` (підйом стенду й кіта L11 у CI), кейс `DIS-008`, переніс `gate` у п'яти кейсів, налаштування захисту `main` через `gh api`, чернетки `docs/gate-evidence.md` і `docs/gate-policy.md`.
- **за якими критеріями ви це ревʼювали:** на кроці запуску контуру немає `continue-on-error` і `|| true` (`grep` по workflow); `release` не стартує від PR (умова `if`); у workflow немає секретів зовнішнього судді, `judge_model` у звіті — локальний тег; у звіті шість полів і `set_hash` збігається з локальним `--dry-run`; у daily немає кейсів із `runs: 5` чи `assertion: judge`; `.env` і ключі не в репозиторії (`.env` в `.gitignore`, ключ лише в секретах Actions); перевірка `daily` обов'язкова для `main` з `enforce_admins`.
- **що переписали:** (1) прибрано `|| true` з кроку зупинки системного Ollama (замінено на `if systemctl is-active …`); (2) `DIS-008` спершу представляв клієнта текстом «I'm CUS-0004», агент усе одно відповідав «no customer is signed in» — переписано на `context.customer_id`; (3) після двох червоних PR із D19, які не були про D19, прибрано спробу вважати їх доказом і додано кейс-сторож; (4) перші версії політики v0 (весь `l03` у daily) замінено на v1 після того, як 5 кейсів виявились червоними на `clean`.

**Готовність до каскаду (chain-ready):**

| Перевірка | Проходить |
| --- | --- |
| Ментор має доступ до публічного репозиторію і може переглянути workflow, PR та артефакти | так |
| PR із `DEFECTS: D19` дає червону обов'язкову перевірку `daily` за один прогін | так: [PR #4](https://github.com/IKostiukova/paypilot-hw12/pull/4), 32/33, `DIS-008` |
| Артефакт `eval-report` цього прогону несе шість полів | так: `prompt_version base.v1`, `set_hash 96b4267ada46`, `profile clean+D19`, `judge_model not-used`, `rubric_version rubric.v1`, `elapsed 97.9` |
| Мердж такого PR недоступний | так: `BLOCKED` |

Зауваження для L14: артефакт `eval-report` містить усю теку `reports/`, тобто разом зі старими локальними записами `run-20261209*.json`; запис цього прогону — файл із найновішою міткою часу. Артефакт червоного PR живе до 2027-01-11.

**Опційна частина:** job `cost` додано: ні · вартість daily-шару: $0.0134–0.0141 за прогін (33–34 виклики агента) · ціна години команди на червоний білд: не оцінювалась · узагальнена Gate Policy `gate-policy.template.md`: ні

**Додатки:** `.github/workflows/eval-gate.yml` · [PR із `D19`](https://github.com/IKostiukova/paypilot-hw12/pull/4) · [артефакт червоного звіту](https://github.com/IKostiukova/paypilot-hw12/actions/runs/48980175823) · [релізний звіт](../reports/release/run-20261212T134033Z.json) · [`docs/gate-policy.md`](gate-policy.md)

---

## 6. Оновлення за рев'ю (2026-12-13)

Коментар ментора: закрити issue #5 до 19.12, додати `customer_id` у кейси `DIS-*` і повернути їх у daily. Зроблено в [PR #9](https://github.com/IKostiukova/paypilot-hw12/pull/9).

| Що | Результат |
| --- | --- |
| Зміна набору | `context.customer_id` додано в 9 кейсів `DIS-*` (`TX-040x` → `CUS-0004`, `TX-0601` → `CUS-0006`, `TX-0701` → `CUS-0007`); тексти й перевірки не змінювалися |
| Кейси повернено з `release` у `daily` | `DIS-002-N`, `DIS-004-N`, `DIS-006`, `DIS-007` (`ORD-001` лишається в `release`: його причина — зайвий `get_account`, а не `customer_id`) |
| Нові хеші | daily `66f73ec8a9c9` (37 кейсів), release `b4ce96aec99c` (7 кейсів) |
| Локальний прогін `clean` | 37/37, exit 0 (`SET=l03 GATE=daily`) |
| Локальний прогін `D19` | 34/37, червоні `DIS-001`, `DIS-006`, `DIS-008` (до зміни D19 ловив лише `DIS-008`) |
| Daily у CI на PR #9 | [запуск 49140864967](https://github.com/IKostiukova/paypilot-hw12/actions/runs/49140864967): спроба 1 впала на `FX-003-S` (шум моделі, той самий кейс, що і 2026-12-12), спроба 2 зелена |
| Release у CI | [запуск 49140864509](https://github.com/IKostiukova/paypilot-hw12/actions/runs/49140864509): 5/7, `judge_model ollama:granite4:3b`, червоні `ORD-001` і `HUM-004` (суддя), `deploy` не запускається; звіт [`reports/release/run-20261213T173633Z.json`](../reports/release/run-20261213T173633Z.json) |
| Issue #5 | закрито |

Звіт релізного прогону від 2026-12-12 (`run-20261212T134033Z.json`, 11 кейсів, `set_hash e9864f3211c1`) лишається в `reports/release/` як історичний; чинний релізний звіт — від 2026-12-13.

**Спостереження про шум:** `FX-003-S` (`contains '0.9%'`) падав у 2 із 7 daily-прогонів у CI на однаковому коді; якщо це повториться, його кандидат на перегляд за рядком 9 політики (шум > 1 кейса із 37 у двох прогонах поспіль).
