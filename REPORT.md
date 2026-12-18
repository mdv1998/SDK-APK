# Аналитический отчет: Статический анализ SDK в приложениях из RuStore

## 1. Сводная статистика по обнаруженным SDK
Проанализировано 10 приложений из RuStore, выявлено 16 SDK (12 РФ, 1 CN, 3 US).
Топ по встречаемости: `rustore-push` (10/10), `appmetrica` (8/10), `firebase-fcm` (5/10), `mytracker` (4/10), `yandex-mapkit` (3/10), `huawei-hms-push` (3/10), `firebase-crashlytics` (3/10).

## 2. Анализ импортозамещения
- Push: `rustore-push` (100%) используется вместе с `firebase-fcm` (50%) и `huawei-hms-push` (30%) для совместимости с GMS/HMS.
- Аналитика: `appmetrica` (80%) и `mytracker` (40%) доминируют над `firebase-analytics` (10%).
- Карты и платежи: в выборке 100% отечественные решения (`yandex-mapkit`, `2gis-sdk`, `sberpay`, `tinkoff-acquiring`).
- Crash reporting: `firebase-crashlytics` (30%) пока чуть опережает `tracer` (20%).

## 3. Основные сложности при детекции
- Обфускация ProGuard/R8 (переименование классов и пакетов).
- Динамическая загрузка модулей и зашифрованные ресурсы в `assets/`.
- Multidex и транзитивные зависимости.
- Пакеты защиты/анти-тампер в финтех-приложениях.
