# Свидетельства ЕК3

Исходный кандидат — `828dc1cf8e66592562805392829fd196fcc47b24`. Комплект сдачи обозначен локальным тегом `ek3`. Для сравнения после объединения коммитов сохранены [Git-идентификаторы проверенных исходников, настроек сборки и проверок](tested-inputs.txt). Следующая команда сравнивает их с тегом сдачи в чистом клоне. Пустой вывод и код 0 означают совпадение.

```sh
git ls-tree ek3 -- .dockerignore .github Dockerfile compose.yaml global.json scripts security src tests | diff - evidence/tested-inputs.txt
```

Стенд 6 декабря 2026 г. по Москве — Linux/arm64 в Docker Engine 29.5.2, один процесс от пользователя `app`, .NET 10.0.15, Production, учебные данные. Образ `campusdesk:ek3`, ID Docker `sha256:ea6b0df6f89fda036853b584f24ee0c1466f2f8bf59154cbb53ada2cf2b4556c`. Config digest `sha256:f717ac12a33625c217b6e184e5936f842d80f1fca934624d9b5c8ef5cfc660e0` связывает платформенный образ с отчётом Trivy. BuildKit при повторной сборке может создать новую аттестацию и новый ID индекса. [Журнал сборки](raw/build.log) · [ID образа](raw/image-id.txt) · [версия исходников](raw/source-commit.txt).

## Проверки свойств

Имена тестов ниже приведены в [исполняемых сценариях](../tests/test_release.py) и [журнале семи интеграционных тестов](raw/tests.log). Тесты создают свои тома и пользователей, сравнивают ответы и состояние до и после операции.

| Угроза, требование и решение | Тест | Наблюдение |
| --- | --- | --- |
| <a id="e-01"></a>E-01. [T-03](../docs/THREAT_MODEL.md#t-03) → [SR-01](../docs/SECURITY_REQUIREMENTS.md#sr-01), [SR-09](../docs/SECURITY_REQUIREMENTS.md#sr-09) → [D-01](../docs/DESIGN_DECISIONS.md#d-01) | [`test_session_and_storage_failure`](../tests/test_release.py#L130), [`test_login_limit_and_uniform_errors`](../tests/test_release.py#L190), [тест часов](../tests/SessionExpiry/Program.cs) | Токен теряет силу после выхода и рестарта. За один тик до 30 минут он действует, ровно на границе отклоняется. После десяти отказов входа одиннадцатый получает 429. [Результат теста часов](raw/session.log) |
| <a id="e-02"></a>E-02. [T-01](../docs/THREAT_MODEL.md#t-01), [T-02](../docs/THREAT_MODEL.md#t-02), [T-05](../docs/THREAT_MODEL.md#t-05) → [SR-02](../docs/SECURITY_REQUIREMENTS.md#sr-02)–[SR-05](../docs/SECURITY_REQUIREMENTS.md#sr-05), [SR-07](../docs/SECURITY_REQUIREMENTS.md#sr-07) → [D-02](../docs/DESIGN_DECISIONS.md#d-02), [D-04](../docs/DESIGN_DECISIONS.md#d-04) | [`test_ticket_lifecycle_and_access`](../tests/test_release.py#L85) | Чужие обращение и комментарии скрыты. Роль в теле даёт 400, чтение аудита студентом — 403, тело свыше лимита — 413. После закрытия комментарий отклонён |
| <a id="e-03"></a>E-03. [T-04](../docs/THREAT_MODEL.md#t-04), [T-06](../docs/THREAT_MODEL.md#t-06), [T-08](../docs/THREAT_MODEL.md#t-08) → [SR-05](../docs/SECURITY_REQUIREMENTS.md#sr-05), [SR-06](../docs/SECURITY_REQUIREMENTS.md#sr-06), [SR-08](../docs/SECURITY_REQUIREMENTS.md#sr-08)–[SR-10](../docs/SECURITY_REQUIREMENTS.md#sr-10), [SR-13](../docs/SECURITY_REQUIREMENTS.md#sr-13) → [D-03](../docs/DESIGN_DECISIONS.md#d-03) | [`test_concurrent_ticket_updates`](../tests/test_release.py#L109), [`test_session_and_storage_failure`](../tests/test_release.py#L130) | Из двух изменений версии 1 принято одно, две итоговые записи аудита учитывают создание. После рестарта сохранились бронь, обращение, комментарий и версии. Тот же том в режиме чтения дал 500 при двух независимых изменениях. Байты файла, видимые данные и аудит остались прежними |
| <a id="e-04"></a>E-04. [T-09](../docs/THREAT_MODEL.md#t-09) → [SR-11](../docs/SECURITY_REQUIREMENTS.md#sr-11), [SR-13](../docs/SECURITY_REQUIREMENTS.md#sr-13) → [D-05](../docs/DESIGN_DECISIONS.md#d-05) | [`test_parallel_overlapping_bundles`](../tests/test_release.py#L64) | Восемь заявок стартовали через барьер. Комплекты делили проектор. Получены один 201, семь 409 и одно событие. Второй ресурс проигравшего комплекта удалось занять отдельно |
| <a id="e-05"></a>E-05. [T-09](../docs/THREAT_MODEL.md#t-09), [T-10](../docs/THREAT_MODEL.md#t-10) → [SR-11](../docs/SECURITY_REQUIREMENTS.md#sr-11)–[SR-13](../docs/SECURITY_REQUIREMENTS.md#sr-13) → [D-02](../docs/DESIGN_DECISIONS.md#d-02), [D-05](../docs/DESIGN_DECISIONS.md#d-05) | [`test_booking_visibility_maintenance_and_intervals`](../tests/test_release.py#L30) | Чужая отмена даёт 404. Студент не создаёт окно обслуживания. Окно исключает пересечение и допускает смежный слот. Повторная отмена даёт 409, отклонённые запросы сохраняют аудит |
| <a id="e-06"></a>E-06. [T-03](../docs/THREAT_MODEL.md#t-03) → [SR-01](../docs/SECURITY_REQUIREMENTS.md#sr-01), [SR-09](../docs/SECURITY_REQUIREMENTS.md#sr-09) → [D-01](../docs/DESIGN_DECISIONS.md#d-01) | [`test_legacy_store`](../tests/test_release.py#L170), [переход на новые пароли](../src/Helpdesk.Api/Store.cs) | Загружен файл старого формата с действительным хешем синтетического пароля. После обновления старый пароль даёт 401, новый открывает обращение с исходными ID владельца и заявки. Доступно создание брони |

## Автоматизированные проверки

| Проверка | Область и первичный результат |
| --- | --- |
| SAST | Semgrep OSS 1.175.0. Пять [правил C#](../security/semgrep.yml) применены ко всем пяти исходным файлам API. Срабатываний и ошибок разбора нет. [JSON](raw/sast.json) |
| Секреты | Gitleaks с базовыми правилами и [правилом для паролей ЕК1](../security/gitleaks.toml). В дереве исходного кандидата совпадений нет. В доступной истории HEAD — 13 исторических совпадений. Значения скрыты, позиции и коммиты сохранены. [Дерево](raw/secrets.json) · [история](raw/secrets-history.json) |
| SCA | NuGet на зафиксированном графе, включая транзитивные пакеты. Источник api.nuget.org, шесть разрешённых пакетов. Инструмент не вернул известных уязвимых зависимостей. [Отчёт](raw/sca.json) · [lock-файл](../src/Helpdesk.Api/packages.lock.json) |
| SBOM и образ | CycloneDX 1.7, 19 компонентов верхнего списка. Trivy 0.74.0 распознал восемь системных пакетов и три .NET deps-файла. В образе 32 строки Medium для 16 различных CVE. [SBOM](raw/sbom.cdx.json) · [скан образа](raw/image.json) · [версия базы](raw/trivy-version.json) |
| DAST | ZAP 2.17.1. [План](../tests/dast.py) создаёт приложение и сканер в отдельной внутренней сети, логинится напрямую и задаёт Bearer только для хоста api. Фиксированные GET и проверка ожидаемого статуса для каждого запроса. Анонимно — 3 маршрута, пользователь — 6, оператор — 7. Все планы завершились, предупреждений по целевому сайту нет. [Гость](raw/zap-anon.json) · [пользователь](raw/zap-user.json) · [оператор](raw/zap-operator.json) |
| Покрытие DAST | У гостя health отвечает 200, resources и bookings — 401. У пользователя пять ответов 200 и один 403 на журнал. У оператора семь ответов 200. Ответы на создание и отмену, владение и конкурентные изменения исследованы интеграционными тестами. [Журнал гостя](raw/zap-anon.log) · [пользователя](raw/zap-user.log) · [оператора](raw/zap-operator.log) |

Для повтора используйте [сценарий полного прогона](../scripts/verify.sh). На локальном Docker выполнен тот же сценарий, который вызывает [конфигурация GitHub Actions](../.github/workflows/ek3.yml). [Журнал сканеров](raw/scans.log) · [Итог автоматической проверки](raw/checks.log) · [контрольные суммы](SHA256SUMS) · [реестр](FINDINGS.md) · [решение](RELEASE.md).

За основу для ЕК3 взята версия проекта из коммита `3709636`.
