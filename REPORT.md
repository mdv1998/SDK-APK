# Статический анализ SDK в приложениях RuStore

## Выборка и метод

Исследованы 12 APK из 11 категорий RuStore. Для каждого приложения использовалась одна сборка, доступная в каталоге в декабре 2026 года. Страницу приложения можно восстановить по имени пакета: `https://www.rustore.ru/catalog/app/<package_name>`. Категории приведены по [справочнику RuStore](https://rustore.ru/help/work-with-rustore-api/api-upload-publication-app/app-category-list).

1. Из каждого скачанного архива выделен APK, если магазин вернул внешнюю ZIP-обёртку. Для анализа зафиксированы SHA-256 APK и `android:versionName` из манифеста.
2. Двоичный манифест прочитан командой `aapt2 dump xmltree --file AndroidManifest.xml <apk>`. Проверены объявления компонентов и имена метаданных. Значения ключей приложений не использовались.
3. Из всех `classes*.dex` прочитаны таблицы определений классов. Для каждого APK один опорный класс дополнительно декомпилирован в JADX 1.5.7 (`--no-res --single-class <класс>`). Имена библиотек сопоставлены по `lib/<ABI>/*.so` без повторного счёта по архитектурам.

В [CSV](apps_analysis.csv) `M` обозначает запись в `AndroidManifest.xml`, `D` — определение класса в DEX, `N` — нативную библиотеку. Один SDK учитывается один раз на APK. Наличие SDK означает, что в сборке найдены его компоненты; статический анализ не устанавливает, включена ли функция в приложении и вызывается ли она на устройстве.

## Сводная статистика

В [базе](sdk_database.json) 23 SDK. В выборке подтверждены 19 из них; суммарно 74 пары «приложение — SDK».

| SDK (ID в CSV) | Приложений из 12 |
| --- | ---: |
| `fcm` | 11 |
| `firebase-crashlytics` | 10 |
| `appmetrica`, `firebase-analytics` | по 9 |
| `appsflyer`, `firebase-perf`, `yandex-mobile-ads` | по 4 |
| `google-play-billing`, `mytracker`, `sentry` | по 3 |
| `google-maps`, `google-mobile-ads`, `meta-app-events`, `rustore-push`, `yandex-mapkit` | по 2 |
| `applovin`, `firebase-auth`, `hms-push`, `vk-id` | по 1 |
| `rustore-pay`, `rustore-billing`, `tbank-acquiring`, `yookassa` | 0 подтверждений |

## Отечественные и зарубежные SDK

Из 74 подтверждений 21 (28,4%) приходится на отечественные SDK (`appmetrica`, `mytracker`, `rustore-push`, `vk-id`, `yandex-mapkit`, `yandex-mobile-ads`), 53 (71,6%) — на зарубежные. Хотя бы один отечественный SDK есть в 10 из 12 сборок, зарубежный — в 12 из 12.

- **Push.** FCM обнаружен в 11 сборках, RuStore Push — в двух (МАКС, ВкусВилл). В обеих сборках с RuStore Push есть и FCM. У Яндекс Погоды одновременно видны Huawei Push Kit и FCM. Это показывает сосуществование нескольких способов доставки в исследуемых сборках.
- **Аналитика.** У AppMetrica и Firebase Analytics по 9 подтверждений; они встречаются вместе в 7 приложениях. myTracker найден в трёх. В Спортс’’ современная и старая ветки AppMetrica учтены как один SDK.
- **Карты и реклама.** Яндекс MapKit и Google Maps найдены по два раза, вместе — во ВкусВилле. Yandex Mobile Ads — в четырёх сборках, Google Mobile Ads — в двух; Спортс’’ содержит оба SDK.
- **Платежи.** В трёх APK обнаружены компоненты Google Play Billing; это не подтверждает доступность покупки через Google Play. Сигнатуры четырёх отечественных платёжных SDK из базы в этих 12 сборках не подтверждены. Возможны другие реализации оплаты, в том числе через веб-интерфейс или внешнее приложение.

Это описательная выборка нескольких категорий и конкретных версий. Доли нельзя переносить на весь RuStore или использовать как оценку изменения рынка во времени.

## Сложности проверки

- **Частичные признаки.** `com.google.android.gms.ads.identifier.AdvertisingIdClient` встречался, в частности, в ОТП Банк Онлайн и Яндекс Метро. Это интерфейс рекламного идентификатора, сам по себе не подтверждающий Google Mobile Ads. В МАКС проверка сопоставления Google Maps нашла `com.google.android.geo.API_KEY` и четыре класса моделей (`LatLng`, `LatLngBounds`, `CameraPosition`, `RuntimeRemoteException`), но не нашла `MapView` или `GoogleMap`. Этого набора недостаточно, чтобы отнести МАКС к подтверждённым находкам Google Maps.
- **Обфускация.** В `ru.yandex.metro` имя класса `com.yandex.mobile.ads.feed.FeedAd` сохранилось, а часть полей в DEX имеет однобуквенные имена. Фрагмент диагностических комментариев JADX для этого класса:

  ```text
  JADX INFO: loaded from: classes2.dex
  JADX INFO: renamed from: a, reason: collision with root package name
  JADX INFO: renamed from: b, reason: collision with root package name
  ```

  JADX заменил эти имена в выводе, поэтому для сигнатур брались исходные имена из DEX. Манифест и `.so` давали независимые признаки: `com.yandex.mobile.ads.common.AdActivity` у Яндекс Метро, `libcrashlytics-handler.so` у Яндекс Погоды. По коротким именам невозможно установить, какой инструмент обфускации применялся.

- **Ограничение декомпилятора.** Первая попытка JADX для `ru.litres.android` завершилась из-за лимита памяти. Класс `com.vk.id.VKIDUser` затем декомпилирован из `classes6.dex`. В манифесте есть независимый признак VK ID — `com.vk.id.internal.auth.RedirectUriReceiverActivity`. Сокращённый лог попыток:

  ```text
  APK, JVM -Xmx1450m: выход 1
  INFO  - loading ...
  ERROR - Process error:
  java.lang.OutOfMemoryError: Java heap space
  classes6.dex, JVM -Xmx1450m: выход 0
  INFO  - loading ...
  INFO  - Saving class 'com.vk.id.VKIDUser' to file 'ru.litres.android.single-dex.java'
  INFO  - done
  ```

- **Динамическая загрузка.** Компоненты в дополнительных APK, удалённых модулях или загружаемых ресурсах не видны в исследуемом APK. Поэтому результат «не подтверждено» относится к конкретному файлу и правилам поиска.

## Исследованные файлы

| Пакет | `versionName` | DEX | SHA-256 APK |
| --- | --- | ---: | --- |
| `com.gamma.scan` | `2.2.59` | 2 | `d9df0230613c9f69f7612fc0c9e14b55204f2b22d7c0c254014c9abc5f9b920e` |
| `com.zvooq.openplay` | `4.122.0rs` | 6 | `e8f1399330c15c6bf583d36f934f3951c3416e852945331223412455fb8eb190` |
| `ru.ivi.client` | `26.11.4.1mob` | 7 | `9e2a2ecc8d83342b6cb818f78c12b6f4075af78bea4509c33688caedea1a0bcc` |
| `ru.litres.android` | `3.170.0(0)-rustore` | 10 | `775b940bb89f0c47690280202c53668bc530660a395bced731a7b9bc2682a6b5` |
| `ru.mos.app` | `4.24` | 5 | `f64f2bf2d7109ab797d6fdd2bafd0f0821e24a74f7b3f098c7d035f93835ac81` |
| `ru.oneme.app` | `26.43.0` | 3 | `5eec0196f119b03d8597423ec0dda2ea5c7991d30447eeec7fda2b13f3389b23` |
| `ru.otpbank.mobile` | `2.21.0-gms` | 5 | `94674dd0ba4e001fed56a8a7612ca10d68908ea39dbda352762b8526a134f305` |
| `ru.rzd.pass` | `2.58.6862` | 7 | `a15fcac3945503a83aa2cbf528b97e09e5695d6c372ad0ba3f856c9d5521f566` |
| `ru.sports` | `6.12.7` | 8 | `67319c472eebad00860691c4182998a55fb37048fe6f838c98f793a9020e0684` |
| `ru.vkusvill` | `26.22.15` | 5 | `7187c9ec542bea1ccc1b360a2385e8c5018e6c75031c91c5503c8bf32a90a4f7` |
| `ru.yandex.metro` | `3.7.9` | 3 | `fc4c23586b2de8b3b3313f5c0e6b527b4c5bd41f5a35cd723df21ba96e6786ba` |
| `ru.yandex.weatherplugin` | `26.12.10` | 4 | `e4fe5a32f4349181b60042a1ace434f850cb9b0154e935db8ae529bc1b56c109` |
