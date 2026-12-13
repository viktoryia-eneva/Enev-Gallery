# Пускане наживо

Списък по ред. Срещу всяка стъпка пише кой я прави. Пароли и ключове **никога** не се пишат в чата, в GitHub или тук; те се слагат само в `backend/local-secrets.txt` (на компютъра) или в Render (за сайта наживо).

## 0. Решено (6 декември 2026)
- **Адрес:** `https://gallery.enevgroup.com`. Това е поддомейн на сайта на агенцията, затова е безплатен. Домейнът се управлява в Netlify, където е enevgroup.com, и там се добавя един запис. Снимките също минават през този адрес, затова не трябва втори.
- **Render:** безплатен план. Сайтът „заспива“ след 15 минути без посетители и се събужда за около минута. Леля ти го събужда сама, когато копира линка от админа, затова Фейсбук го намира буден. Ако посетителите започнат да чакат, Starter струва 7 $ на месец и сменя само един ред в `render.yaml`.
- **Приложение на телефона:** админът (`/admin`) се слага на началния екран като приложение, с иконка „Enev Gallery“. На Android това става от менюто на Chrome с „Инсталиране на приложението“ или „Добавяне към началния екран“. На iPhone става от Safari: „Сподели“ и после „Добави към началния екран“. Публичната карта не предлага инсталиране, защото е за клиентите.

## 1. Cloudflare R2 – хранилище за снимките (ти)
1. Регистрация в https://dash.cloudflare.com. Безплатно е до 10 GB, което стига за около 20 000 снимки.
2. R2 → **Create bucket** с име `enev-gallery`, местоположение Europe. Кофата остава **частна**, защото снимките минават през сайта.
3. R2 → **Manage API tokens** → Create token. Право: **Object Read & Write**, само за `enev-gallery`. Пазиш трите стойности: Account ID, Access Key ID и Secret Access Key.
4. Слагаш ги в `backend/local-secrets.txt` като `GALLERY_R2_ACCOUNT_ID` (32 знака), `GALLERY_R2_ACCESS_KEY_ID` (32 знака) и `GALLERY_R2_SECRET_ACCESS_KEY` (64 знака) и пускаш `cd backend; .venv\Scripts\python check_r2.py`. Ред за кофата не се слага там, иначе демото качва в истинската кофа. ✅ Направено на 7 декември 2026.

## 2. Ключ за сателита – Esri (ти)
1. Безплатен акаунт „ArcGIS Location Platform“ на https://location.arcgis.com.
2. Създаваш **API key** с право само за **Basemaps**. В Referrers слагаш `https://gallery.enevgroup.com/*`, за да не може ключът да се ползва от друг сайт.
3. Адресът за Render е `https://ibasemaps-api.arcgis.com/arcgis/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}?token=` + ключът.
4. Ключът е в `backend/local-secrets.txt` като `GALLERY_ESRI_KEY`. ✅ Направено на 7 декември 2026, с ключ `enev-gallery-satellite`, който е само за базови карти и за адресите на сайта и localhost. **Изтича след една година (около 6 декември 2027).** Преди това в ArcGIS се генерира нов ключ и се сменя в Render; иначе сателитът спира, а останалото работи.

## 3. Истинската база (аз, след твое „да“)
1. Ти слагаш в `backend/local-secrets.txt` адреса на истинския проект като `GALLERY_ADMIN_DATABASE_URL` и нова дълга парола като `GALLERY_APP_DB_PASSWORD`.
2. Аз пускам `setup_db.py --real --dry-run`. Пробата прави всичко, проверява го и после го отменя. Показвам ти резултата.
3. Ако е наред, пускам `setup_db.py --real`. Добавя се само частта `gallery` и потребителят `gallery_app`. Данните в Management System не се променят и не се четат.
4. Адресът за Render (`GALLERY_DATABASE_URL`) е същият, но с потребител `gallery_app` и неговата парола.

✅ Направено на 7 декември 2026. Проверено е, че `gallery_app` влиза в базата, чете екскурзиите и няма достъп до пътниците. Главният адрес (`postgres`) беше нужен само за тази стъпка, затова след нея се трие от `local-secrets.txt`.

## 4. Входът на леля ти (тя и ти)
1. Тя си избира парола от поне 12 знака.
2. Командата `cd backend; .venv\Scripts\python make_password_hash.py` превръща паролата в хеш. В Render се слагат само хешът (`GALLERY_PASSWORD_HASH`) и нейният имейл (`GALLERY_ADMIN_EMAIL`).

## 5. Render и адресът (ти, аз казвам какво къде)
1. На https://dashboard.render.com избираш **New → Blueprint** и репото `Enev-Gallery`. Render чете `render.yaml` и пита за всяка стойност:

   | Настройка | Стойност |
   | --- | --- |
   | `GALLERY_PUBLIC_URL`, `GALLERY_FRONTEND_URL` | `https://gallery.enevgroup.com` |
   | `GALLERY_DATABASE_URL` | от стъпка 3 |
   | `GALLERY_ADMIN_EMAIL`, `GALLERY_PASSWORD_HASH` | от стъпка 4 |
   | `GALLERY_R2_ACCOUNT_ID`, `GALLERY_R2_ACCESS_KEY_ID`, `GALLERY_R2_SECRET_ACCESS_KEY` | от стъпка 1 |
   | `VITE_SATELLITE_TILES` | от стъпка 2 |

   `GALLERY_SECRET_KEY` Render го прави сам. Ако липсва нещо, сайтът отказва да тръгне и пише какво липсва, така че няма как да тръгне полуработещ.
2. В Render отваряш Settings → **Custom Domains** → `gallery.enevgroup.com`. Render показва адрес от вида `enev-gallery.onrender.com`.
3. В Netlify отваряш Domains → `enevgroup.com` → DNS records → **Add new record**. Записът е от тип `CNAME`, с име `gallery` и стойност адреса от Render.
4. Обратно в Render натискаш **Verify**. Render сам слага https, което отнема до около час.

✅ Стъпки 4 и 5 са направени на 7 декември 2026. Входът е с `enevgroupltd@gmail.com`. Сайтът работи на https://gallery.enevgroup.com (и на https://enev-gallery.onrender.com). Проверено е, че базата отговаря, админът е заключен без вход, документацията на API е скрита и сателитният ключ е в сайта. Render не пуска нова версия сам (`autoDeploy: false`): след промяна в кода се натиска **Manual Deploy** в Render.

## 6. Проверка наживо (заедно)
- Картата и албумите се отварят на компютър и на телефон, а сателитът се вижда при отваряне на град.
- Леля ти слага админа на телефона си като приложение, влиза, качва снимки от една истинска екскурзия и публикува.
- Линкът минава през https://developers.facebook.com/tools/debug/ и показва корица, име и дати.
- „Копирай линк“ работи на телефона. Това се проверява чак наживо, защото изисква https.
- Изтеглянето на една снимка и на ZIP работи.

## 7. Видео (13 декември 2026)
1. Истинската база получава таблицата `gallery.videos`: аз пускам `setup_db.py --real --dry-run`, показвам резултата и след твоето „да“ пускам `setup_db.py --real`. Нужен е пак `GALLERY_ADMIN_DATABASE_URL` с потребител `postgres` (от `enev-bus-check\backend\local-secrets.txt`), който после се трие.
2. В Render: **Manual Deploy → Deploy latest commit**. Образът вече съдържа FFmpeg, а сайтът отказва да тръгне без него.
3. Място: 10 GB в R2 стигат за около 300 клипа по 30 MB заедно със снимките. Видеата минават през сайта в Render, а безплатният план има ограничен трафик на месец. Ако клиповете се гледат много, ще го видим в Render → Metrics.
