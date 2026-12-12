# CampusDesk (ex SeminarDesk)

В CampusDesk студент бронирует аудиторию, рабочее место или комплект оборудования. Если проектор занят, сервис отклоняет весь комплект и оставляет аудиторию свободной. О поломке можно сообщить оператору через обращение. На время ремонта оператор закрывает ресурс для бронирования.

## ЕК3

**Сдаваемая версия** [`ek3`](https://github.com/Satariman/emotion./tree/ek3), коммит [`a5ee358`](https://github.com/Satariman/emotion./commit/a5ee358aa28a2e591140b6bf61e08749267285c6). [GitHub Actions для тега](https://github.com/Satariman/emotion./actions/runs/48982777276) прошёл 12 декабря 2026 года. Допускаем запуск на одном локальном учебном стенде с синтетическими данными.

| Критерий ЕК3 | Где посмотреть результат |
| --- | --- |
| **5.1. Инженерный контур** | [Паспорт](PROJECT.md), [требования](docs/SECURITY_REQUIREMENTS.md), [угрозы](docs/THREAT_MODEL.md), [решения](docs/DESIGN_DECISIONS.md) и [проверки E-01–E-06](evidence/INDEX.md#проверки-свойств). [Как устранили пять High](evidence/FINDINGS.md#исправление-образа) |
| **5.2. Триаж и критерий допуска** | [Реестр находок](evidence/FINDINGS.md), [условия G1–G4](security/GATE.md). В [дополнительном эксперименте F-07](evidence/FINDINGS.md#f-07) прервали запись перед заменой файла и проверили восстановление данных и аудита |
| **5.3. Остаточный риск** | [Решение об условном выпуске](evidence/RELEASE.md) и [сравнение двух мер для util-linux](evidence/RELEASE.md#сравнение-мер-для-f-05) |
| **5.4. Воспроизводимость** | [Инструкция](#как-повторить-проверки), [конфигурация CI](.github/workflows/ek3.yml), [образ, SBOM и отчёты тега](evidence/INDEX.md) |
| **5.5. Вклад и ИИ** | [Вклад M1 и M2](CONTRIBUTIONS.md#ек3), [использование ИИ и проверка результатов](AI_USAGE.md#ек3) |

### Как повторить проверки

В чистой копии репозитория выполните команды ниже. Нужны Bash, Docker, Python 3.9+, Git и сеть.

```sh
git switch --detach a5ee358aa28a2e591140b6bf61e08749267285c6
./scripts/verify.sh
```

В [прогоне тега](evidence/INDEX.md) прошли восемь интеграционных тестов, проверка срока сессии и эксперимент с прерыванием записи. Новые отчёты появятся в `artifacts/`. Результаты сканирования зависят от даты обновления базы уязвимостей.

Для короткой демонстрации запустите тест одновременного бронирования.

```sh
docker build -t campusdesk:ek3 .
python3 tests/test_release.py CampusRelease.test_parallel_overlapping_bundles
```

Из восьми заявок проходит одна. Остальные получают `409`. В аудите появляется одна запись, а второй ресурс отклонённого комплекта остаётся свободным.

## Быстрый запуск

Нужны Docker Compose и OpenSSL. Выполните команды из корня проекта.

```sh
test -f .env || ./scripts/init-env.sh
docker compose up --build -d
curl -fsS http://127.0.0.1:5080/health
```

Когда API запустится, `/health` вернёт `"status":"ok"`. Чтобы остановить стенд, выполните `docker compose down`.

## Работа с API

Войдите через `POST /auth/login` с логином `alice`, `bob` или `operator` и соответствующим паролем из `.env`. В следующие запросы добавьте заголовок `Authorization: Bearer <token>`.

- `GET /resources` показывает каталог. Параметры `start` и `end` оставляют только свободные ресурсы.
- `POST /bookings` бронирует комплект. Для брони укажите `resourceIds`, `start` и `end`. Даты передавайте с часовым поясом.
- `GET /bookings` показывает брони. `POST /bookings/{id}/cancel` освобождает весь комплект.
- `POST /maintenance` задаёт окно обслуживания, а `GET /bookings/audit` показывает журнал. Оба запроса доступны оператору. Обращение о поломке можно создать через `POST /tickets`.

## Swagger

Нужен .NET SDK 10 и файл `.env` из быстрого запуска. Если Compose уже занял порт 5080, сначала остановите его.

```sh
set -a
. ./.env
set +a
dotnet run --project src/Helpdesk.Api --launch-profile local
```

В [Swagger UI](http://127.0.0.1:5080/swagger) получите токен через `POST /auth/login` и вставьте его в **Authorize**.

## Postman

Импортируйте [коллекцию](postman/SeminarDesk.postman_collection.json). Задайте `baseUrl` как `http://127.0.0.1:5080` и заполните `alicePassword`, `bobPassword` и `operatorPassword` из `.env`. Запустите всю коллекцию через **Collection Runner**. Коллекция предназначена для ручного исследования; свидетельства кандидата приведены в индексе CI.
