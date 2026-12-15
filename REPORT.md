# Аналитический отчёт по использованию SDK в Android-приложениях RuStore

## 1. Сводная статистика

В рамках работы рассмотрены **10 Android-приложений** из каталога RuStore и сформирована база знаний из **25 SDK**. В таблице анализа учтено **62 сочетания «приложение — SDK»**, представляющих **19 различных SDK**.

Наиболее часто в выборке встречаются:

- **Firebase Cloud Messaging** — 9 из 10 приложений (90,0%).
- **AppMetrica Android SDK** — 8 из 10 приложений (80,0%).
- **Google Sign-In** — 7 из 10 приложений (70,0%).
- **Yandex Mobile Ads** — 4 из 10 приложений (40,0%).
- **AppMetrica Push SDK** — 4 из 10 приложений (40,0%).
- **Huawei Push Kit** — 3 из 10 приложений (30,0%).
- **RuStore Push SDK** — 3 из 10 приложений (30,0%).
- **Firebase Crashlytics** — 3 из 10 приложений (30,0%).
- **DivKit Android** — 3 из 10 приложений (30,0%).
- **MyTracker Android SDK** — 3 из 10 приложений (30,0%).
- **Google Analytics for Firebase** — 3 из 10 приложений (30,0%).
- **AppsFlyer Android SDK** — 2 из 10 приложений (20,0%).
- **Google ML Kit Barcode Scanning** — 2 из 10 приложений (20,0%).
- **Yandex Login SDK** — 2 из 10 приложений (20,0%).
- **Yandex MapKit** — 2 из 10 приложений (20,0%).
- **Sentry Android** — 1 из 10 приложений (10,0%).
- **Firebase Performance Monitoring** — 1 из 10 приложений (10,0%).
- **Firebase Remote Config** — 1 из 10 приложений (10,0%).
- **myTarget SDK** — 1 из 10 приложений (10,0%).

Распределение показывает, что в исследуемой выборке чаще всего представлены средства доставки push-уведомлений, аналитики и авторизации. Одно приложение может содержать несколько SDK, поэтому сумма долей по библиотекам превышает 100%.

## 2. Анализ импортозамещения

Для оценки использовано происхождение поставщика, указанное в базе знаний SDK. В выборке получено следующее распределение:

| Происхождение SDK | Число пар «приложение — SDK» | Доля от всех пар |
|---|---:|---:|
| Российские решения (RU) | 24 | 38,7% |
| Зарубежные решения (US, CN) | 19 | 30,6% |
| Происхождение не классифицировано | 19 | 30,6% |
| **Всего** | **62** | **100%** |

Если учитывать только записи с известным происхождением (43 пар), доля российских SDK составляет **55,8%**, зарубежных — **44,2%**. Для 19 пар происхождение не указано, поэтому их нельзя корректно отнести ни к одной из этих групп.

Основные наблюдения:

1. **Push-уведомления.** В выборке одновременно представлены российские решения RuStore Push и AppMetrica Push, а также зарубежные Firebase Cloud Messaging и Huawei Push. Это указывает на сосуществование нескольких технологических экосистем.
2. **Аналитика.** AppMetrica и MyTracker представлены наряду с Firebase Analytics и AppsFlyer. По одной только записи о библиотеке нельзя заключить, что отечественное решение полностью заменило зарубежное.
3. **Авторизация.** В выборке отмечены Google Sign-In и Yandex Login. Наличие одного механизма не доказывает отсутствие других способов входа.
4. **Интерпретация.** Полученные значения характеризуют только рассматриваемую выборку и не являются статистикой по всему каталогу RuStore.

## 3. Сложности статического анализа

- **Обфускация кода (ProGuard/R8).** Имена классов и методов могут быть сокращены или изменены. Поэтому поиск по одному имени класса недостаточен; желательно сопоставлять package-префиксы, компоненты манифеста и нативные библиотеки.
- **Изменение состава приложения.** Разные версии одного приложения могут содержать разные версии SDK и разные наборы зависимостей. В отчёте необходимо фиксировать версию APK и контрольную сумму файла.
- **Динамическая загрузка.** Библиотеки, загружаемые после установки, могут отсутствовать в исследуемом APK и не обнаруживаться статическими средствами.
- **Split APK и App Bundle.** Анализ только одного APK-файла может не охватывать компоненты, распространяемые отдельными split-пакетами.
- **Ложноположительные совпадения.** Отдельный класс или строка может быть вспомогательным компонентом либо совпадать по имени. Надёжнее подтверждать SDK несколькими независимыми признаками.
- **Ограничение вывода.** Наличие класса SDK подтверждает присутствие соответствующего компонента в сборке, но не доказывает активное использование всех его функций.

**Ограничения воспроизводимости.** Статистика в отчёте рассчитана по записям `apps_analysis.csv`. В комплекте не приложены исходные APK, их версии и контрольные суммы, поэтому независимую повторную проверку каждого признака в рамках этой работы выполнить нельзя. Приведённые package-префиксы, имена классов и нативные библиотеки следует рассматривать как зафиксированные признаки для последующей верификации. Для окончательного подтверждения состава SDK необходимо получить APK указанных версий, выполнить анализ JADX/Apktool и сохранить воспроизводимые доказательства.


## 4. Источники

### 4.1. Инструменты

1. JADX. Декомпилятор DEX в Java: https://github.com/skylot/jadx.
2. Apktool. Инструмент декодирования APK и ресурсов: https://apktool.org/.
3. Python: https://www.python.org/.
4. pytest: https://docs.pytest.org/.
5. jsonschema: https://python-jsonschema.readthedocs.io/.
6. RuStore: https://www.rustore.ru/.

### 4.2. Каталог исследуемых приложений

1. Яндекс Календарь (`com.yandex.calendar.app`) — https://www.rustore.ru/catalog/app/com.yandex.calendar.app.
2. Кинопоиск (`ru.kinopoisk`) — https://www.rustore.ru/catalog/app/ru.kinopoisk.
3. МАКС (`ru.oneme.app`) — https://www.rustore.ru/catalog/app/ru.oneme.app.
4. Яндекс Книги (`ru.plus.bookmate`) — https://www.rustore.ru/catalog/app/ru.plus.bookmate.
5. Пятёрочка (`ru.pyaterochka.app.browser`) — https://www.rustore.ru/catalog/app/ru.pyaterochka.app.browser.
6. Яндекс Переводчик (`ru.yandex.translate`) — https://www.rustore.ru/catalog/app/ru.yandex.translate.
7. Яндекс Погода (`ru.yandex.weatherplugin`) — https://www.rustore.ru/catalog/app/ru.yandex.weatherplugin.
8. Дзен (`ru.zen.android`) — https://www.rustore.ru/catalog/app/ru.zen.android.
9. Яндекс Карты (`ru.yandex.yandexmaps`) — https://www.rustore.ru/catalog/app/ru.yandex.yandexmaps.
10. Telegram (`org.telegram.messenger`) — https://www.rustore.ru/catalog/app/org.telegram.messenger.

### 4.3. SDK и репозитории разработчиков

- AppMetrica Android SDK — https://github.com/appmetrica/appmetrica-sdk-android.
- AppMetrica Push SDK — https://github.com/appmetrica/push-sdk-android.
- AppsFlyer Android SDK — https://repo.maven.apache.org/maven2/com/appsflyer/af-android-sdk/.
- 2GIS Android SDK — https://github.com/2gis/mobile-sdk-android-demo.
- DivKit Android — https://github.com/divkit/divkit.
- Google Analytics for Firebase — https://github.com/firebase/firebase-android-sdk.
- Firebase Crashlytics — https://github.com/firebase/firebase-android-sdk.
- Firebase Cloud Messaging — https://github.com/firebase/firebase-android-sdk.
- Firebase Performance Monitoring — https://github.com/firebase/firebase-android-sdk/tree/master/firebase-perf.
- Firebase Remote Config — https://github.com/firebase/firebase-android-sdk/tree/master/firebase-config.
- Google Sign-In — https://dl.google.com/dl/android/maven2/com/google/android/gms/play-services-auth/.
- Huawei Push Kit — https://github.com/HMS-Core/hms-push-clientdemo-android.
- Google ML Kit Barcode Scanning — https://dl.google.com/dl/android/maven2/com/google/mlkit/barcode-scanning/.
- myTarget SDK — https://github.com/myTargetSDK/mytarget-android.
- MyTracker Android SDK — https://github.com/myTrackerSDK/mytracker-android.
- RuStore Billing SDK (legacy) — https://github.com/rustore-dev/rustore-sdk-billing-example.
- RuStore Push SDK — https://github.com/rustore-dev/rustore-sdk-push-example.
- RuStore Review SDK — https://github.com/rustore-dev/rustore-sdk-review-example.
- RuStore App Update SDK — https://github.com/rustore-dev/rustore-sdk-update-example.
- Sentry Android — https://github.com/getsentry/sentry-java.
- Tinkoff Acquiring SDK (legacy) — https://github.com/tinkoff-mobile-tech/tinkoff-asdk-android.
- VK ID SDK — https://github.com/VKCOM/vkid-android-sdk.
- Yandex Mobile Ads — https://github.com/yandexmobile/yandex-ads-sdk-android.
- Yandex Login SDK — https://github.com/yandexmobile/yandex-login-sdk-android.
- Yandex MapKit — https://github.com/yandexmobile/yandexmapkit-android.

**Состав комплекта:** `sdk_database.json` — база знаний SDK; `apps_analysis.csv` — таблица приложений и признаков; `REPORT.md` — аналитический отчёт.
