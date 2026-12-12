# Свидетельства ЕК3

## Происхождение и границы

Сдаваемая версия — [тег `ek3`](https://github.com/Satariman/emotion./tree/ek3), коммит [`a5ee358aa28a2e591140b6bf61e08749267285c6`](https://github.com/Satariman/emotion./commit/a5ee358aa28a2e591140b6bf61e08749267285c6). 12 декабря 2026 года прошли оба запуска для этого коммита — [ветка main](https://github.com/Satariman/emotion./actions/runs/48982468569) и [тег ek3](https://github.com/Satariman/emotion./actions/runs/48982777276). В [raw/](raw/) сохранены все 23 файла из прогона **тега**. Сам тег фиксирует исходники, а этот комплект отчётов добавлен в `main` после проверки.

| Объект | Как проверить |
| --- | --- |
| Исходники | [Коммит](raw/source-commit.txt), [дерево src](raw/source-tree.txt), [девять входов сборки и проверок](tested-inputs.txt) |
| Стенд | Linux/amd64, Docker, Production, один процесс `app`, синтетические данные. [Стенд тестов](../tests/stand.py) запускает контейнеры напрямую. Compose используется для ручного запуска |
| Образ | `sha256:2ee78327fd0f9e5c277803ebfd9776167ce5ee8be9cc48aec01b23e2eb792859`. Docker Image ID совпадает в [сборке](raw/build.log), [docker inspect](raw/image-id.txt) и [Trivy](raw/image.json). Отдельная сборка может получить другой ID |
| Артефакт | [campusdesk-release-evidence](https://github.com/Satariman/emotion./actions/runs/48982777276/artifacts/16620193396), SHA-256 архива `2e3a1481f546f43ecd3abaf932627cd73aa273450e4def48b1bffed9845fca2c`. После 26 декабря 2026 года используйте [копию в Git](raw/) и [контрольные суммы файлов](SHA256SUMS) |
| До исправления | Отдельно сохранены [отчёт Trivy](before/image.json), [коммит](before/source-commit.txt), [идентификатор образа](before/image-id.txt) и [версия базы](before/trivy-version.json) из [упавшего CI](https://github.com/Satariman/emotion./actions/runs/48548936804). [Сравнение версий](FINDINGS.md#исправление-образа) |

Проверка из корня `main`. Команда `diff` должна завершиться без вывода, а проверка сумм — показать `OK` для каждого файла.

```sh
git ls-tree a5ee358aa28a2e591140b6bf61e08749267285c6 -- .dockerignore .github Dockerfile compose.yaml global.json scripts security src tests | diff - evidence/tested-inputs.txt
(cd evidence && shasum -a 256 -c SHA256SUMS)
(cd evidence/before && shasum -a 256 -c SHA256SUMS)
```

## Проверки свойств

Имена тестов ниже приведены в [исполняемых сценариях](../tests/test_release.py) и [журнале восьми интеграционных тестов](raw/tests.log). Тесты создают свои тома и пользователей, сравнивают ответы и состояние до и после операции.

| Угроза, требование и решение | Тест | Наблюдение |
| --- | --- | --- |
| <a id="e-01"></a>E-01. [T-03](../docs/THREAT_MODEL.md#t-03) → [SR-01](../docs/SECURITY_REQUIREMENTS.md#sr-01), [SR-09](../docs/SECURITY_REQUIREMENTS.md#sr-09) → [D-01](../docs/DESIGN_DECISIONS.md#d-01) | [`test_session_and_storage_failure`](../tests/test_release.py#L130), [`test_login_limit_and_uniform_errors`](../tests/test_release.py#L190), [тест часов](../tests/SessionExpiry/Program.cs) | Токен теряет силу после выхода и рестарта. За один тик до 30 минут он действует, ровно на границе отклоняется. После десяти отказов входа одиннадцатый получает 429. [Результат теста часов](raw/session.log) |
| <a id="e-02"></a>E-02. [T-01](../docs/THREAT_MODEL.md#t-01), [T-02](../docs/THREAT_MODEL.md#t-02), [T-05](../docs/THREAT_MODEL.md#t-05) → [SR-02](../docs/SECURITY_REQUIREMENTS.md#sr-02)–[SR-05](../docs/SECURITY_REQUIREMENTS.md#sr-05), [SR-07](../docs/SECURITY_REQUIREMENTS.md#sr-07) → [D-02](../docs/DESIGN_DECISIONS.md#d-02), [D-04](../docs/DESIGN_DECISIONS.md#d-04) | [`test_ticket_lifecycle_and_access`](../tests/test_release.py#L85) | Чужие обращение и комментарии скрыты. Роль в теле даёт 400, чтение аудита студентом — 403, тело свыше лимита — 413. После закрытия комментарий отклонён |
| <a id="e-03"></a>E-03. [T-04](../docs/THREAT_MODEL.md#t-04), [T-06](../docs/THREAT_MODEL.md#t-06), [T-08](../docs/THREAT_MODEL.md#t-08) → [SR-05](../docs/SECURITY_REQUIREMENTS.md#sr-05), [SR-06](../docs/SECURITY_REQUIREMENTS.md#sr-06), [SR-08](../docs/SECURITY_REQUIREMENTS.md#sr-08)–[SR-10](../docs/SECURITY_REQUIREMENTS.md#sr-10), [SR-13](../docs/SECURITY_REQUIREMENTS.md#sr-13) → [D-03](../docs/DESIGN_DECISIONS.md#d-03) | [`test_concurrent_ticket_updates`](../tests/test_release.py#L109), [`test_session_and_storage_failure`](../tests/test_release.py#L130) | Из двух изменений версии 1 принято одно, две итоговые записи аудита учитывают создание. После рестарта сохранились бронь, обращение, комментарий и версии. Тот же том в режиме чтения дал 500 при двух независимых изменениях. Байты файла, видимые данные и аудит остались прежними |
| <a id="e-04"></a>E-04. [T-09](../docs/THREAT_MODEL.md#t-09) → [SR-11](../docs/SECURITY_REQUIREMENTS.md#sr-11), [SR-13](../docs/SECURITY_REQUIREMENTS.md#sr-13) → [D-05](../docs/DESIGN_DECISIONS.md#d-05) | [`test_parallel_overlapping_bundles`](../tests/test_release.py#L64) | Восемь заявок стартовали через барьер. Комплекты делили проектор. Получены один 201, семь 409 и одно событие. Второй ресурс проигравшего комплекта удалось занять отдельно |
| <a id="e-05"></a>E-05. [T-09](../docs/THREAT_MODEL.md#t-09), [T-10](../docs/THREAT_MODEL.md#t-10) → [SR-11](../docs/SECURITY_REQUIREMENTS.md#sr-11)–[SR-13](../docs/SECURITY_REQUIREMENTS.md#sr-13) → [D-02](../docs/DESIGN_DECISIONS.md#d-02), [D-05](../docs/DESIGN_DECISIONS.md#d-05) | [`test_booking_visibility_maintenance_and_intervals`](../tests/test_release.py#L30) | Чужая отмена даёт 404. Студент не создаёт окно обслуживания. Окно исключает пересечение и допускает смежный слот. Повторная отмена даёт 409, отклонённые запросы сохраняют аудит |
| <a id="e-06"></a>E-06. [T-03](../docs/THREAT_MODEL.md#t-03) → [SR-01](../docs/SECURITY_REQUIREMENTS.md#sr-01), [SR-09](../docs/SECURITY_REQUIREMENTS.md#sr-09) → [D-01](../docs/DESIGN_DECISIONS.md#d-01) | [`test_legacy_store`](../tests/test_release.py#L170), [переход на новые пароли](../src/Helpdesk.Api/Store.cs) | Загружен файл старого формата с действительным хешем синтетического пароля. После обновления старый пароль даёт 401, новый открывает обращение с исходными ID владельца и заявки. Доступно создание брони |

Отдельный тест [изолирует две сессии одного пользователя](../tests/test_release.py#L197). После выхода из первой сессии она теряет доступ, а из второй по-прежнему можно читать и создавать обращения.

### Дополнительное исследование аварийного прерывания

[Сценарий](../tests/test_crash.py) с временным перехватчиком остановил процесс перед заменой файла. [Журнал GitHub Actions](raw/crash.log) подтверждает сохранность прежнего файла, обращения и аудита, наличие оставшегося временного файла, успешную последующую запись и повторный рестарт. Гипотеза, влияние и ограничения — в [F-07](FINDINGS.md#f-07).

## Автоматизированные проверки

| Проверка | Область и первичный результат |
| --- | --- |
| SAST | Semgrep OSS 1.175.0. Пять [правил C#](../security/semgrep.yml) применены ко всем пяти исходным файлам API. Срабатываний и ошибок разбора нет. [JSON](raw/sast.json) |
| Секреты | Gitleaks с базовыми правилами и [правилом для паролей ЕК1](../security/gitleaks.toml). В снимке тега без каталога `evidence/` совпадений нет. В истории до `a5ee358` включительно — 13 исторических совпадений. Значения скрыты, позиции и коммиты сохранены. [Дерево](raw/secrets.json), [история](raw/secrets-history.json) |
| SCA | NuGet на зафиксированном графе, включая транзитивные пакеты. Источник api.nuget.org, шесть разрешённых пакетов. Инструмент не вернул известных уязвимых зависимостей. [Отчёт](raw/sca.json), [lock-файл](../src/Helpdesk.Api/packages.lock.json) |
| SBOM и образ | CycloneDX, 108 компонентов верхнего списка. Trivy 0.74.0 исследовал системные пакеты и три .NET deps-файла. В образе 58 срабатываний (53 Medium и 5 Low) на 32 разные CVE (29 Medium и 3 Low). High и Critical нет. [SBOM](raw/sbom.cdx.json), [скан образа](raw/image.json), [версия базы](raw/trivy-version.json) |
| DAST | ZAP 2.17.1. [План](../tests/dast.py) создаёт приложение и сканер в отдельной внутренней сети, логинится напрямую и задаёт Bearer только для хоста api. Фиксированные GET и проверка ожидаемого статуса для каждого запроса. Анонимно — 3 маршрута, пользователь — 6, оператор — 7. Все планы завершились, предупреждений по целевому сайту нет. [Гость](raw/zap-anon.json), [пользователь](raw/zap-user.json), [оператор](raw/zap-operator.json) |
| Покрытие DAST | У гостя health отвечает 200, resources и bookings — 401. У пользователя пять ответов 200 и один 403 на журнал. У оператора семь ответов 200. Ответы на создание и отмену, владение и конкурентные изменения исследованы интеграционными тестами. [Журнал гостя](raw/zap-anon.log), [пользователя](raw/zap-user.log), [оператора](raw/zap-operator.log) |

Для повтора используйте [сценарий полного прогона](../scripts/verify.sh). Прогон выполняет [конфигурация GitHub Actions](../.github/workflows/ek3.yml). [Журнал сканеров](raw/scans.log), [Итог автоматической проверки](raw/checks.log), [контрольные суммы](SHA256SUMS), [реестр](FINDINGS.md), [решение](RELEASE.md).

Основа ЕК3 — [версия ЕК1](https://github.com/Satariman/emotion./commit/3709636).
