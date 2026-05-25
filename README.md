# 🌌 Blackhole Exchange System (ISP)

Комплексна система для інтернет-провайдерів, призначена для автоматизації блокування (BGP Blackholing та DNS RPZ) на основі списків MISP та UABlocklist, а також для управління партнерськими підключеннями та сторінками-заглушками (Captive Portal).

## 📌 Архітектура

- Збір даних: Python-скрипти (Fetchers) завантажують дані, звіряють їх із білими списками RIPE (ASN) і зберігають у базі даних.
- Генерація: Наглядач (Watcher) відстежує зміни в базі даних і генерує конфігурації для BIRD та NSD.
- Мережеві демони: BIRD 2 анонсує заблоковані IP на бордер-роутер (по BGP), NSD віддає зону блокування (NXDOMAIN/CNAME) рекурсорам.
- (Опціонально) API та Партнерська програма: FastAPI бекенд для автоматизації заявок на піринг від інших провайдерів.
- (Опціонально) Web-заглушки: Nginx-сервер обслуговує сторінку блокування ресурсів (на вимогу закону) та Captive Portal «Немає грошей».

## 🛠 1. Підготовка сервера
Рекомендована ОС: Debian 12 або Ubuntu 22.04/24.04.  
**Усі команди виконуються від імені користувача root (або через sudo).**

Оновлюємо систему та встановлюємо пакети:

```Bash
apt update && apt dist-upgrade -y
apt install -y nginx certbot python3-certbot-nginx bird2 nsd mariadb-server \
               python3 python3-venv python3-pip curl git sudo
```
Створюємо системного користувача та каталоги:
```Bash
useradd -m -s /bin/bash hole
cd /opt
git clone https://github.com/mrarchitector/BlackHOLE.git hole
chown -R hole:hole /opt/hole
```

## 🗄 2. Налаштування бази даних (MariaDB/MySQL)
Запустіть mysql_secure_installation (встановіть пароль root, вимкніть віддалений доступ root).  
Потім увійдіть у консоль mysql -u root -p і виконайте:

```SQL
CREATE DATABASE blackhole CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'hole_user'@'localhost' IDENTIFIED BY 'ТВОЙ_СЛОЖНЫЙ_ПАРОЛЬ';
GRANT ALL PRIVILEGES ON blackhole.* TO 'hole_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```
Імпортуємо структуру БД (файли schema.sql та partners.sql знаходяться у папці /opt/hole/sql/):
```Bash
mysql -u hole_user -p blackhole < /opt/hole/sql/schema.sql
mysql -u hole_user -p blackhole < /opt/hole/sql/partners.sql
```

## 🐍 3. Розгортання середовища Python
Переходимо до нашого користувача та налаштовуємо віртуальне середовище:

```Bash
su - hole
cd /opt/hole
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
exit # Повертаємося до root
```

## ⚙️ 4. Конфигурация проекта

### 4.1 Змінні середовища (.env)
Скопіюйте cp /opt/hole/.env.example /opt/hole/.env та відредагуйте:

```Bash
nano /opt/hole/.env
```
Вкажіть паролі до бази даних, токени MISP/UABlocklist та логін/пароль для адміністративної панелі.  
**Важливо**: захистіть файл:

```Bash
chmod 600 /opt/hole/.env
chown hole:hole /opt/hole/.env
```

### 4.2 Налаштування BIRD 2 (BGP)
Відкрийте файл /etc/bird/bird.conf  
Закоментуйте протокол static (якщо він увімкнений за замовчуванням).  
У кінці файлу додайте інклюд:  

```Plaintext
include "/opt/hole/bird/bird_blackhole.conf";
```

### 4.3 Налаштування NSD (DNS RPZ)
Відкрийте файл /etc/nsd/nsd.conf і додайте в кінці файлу:

```Plaintext
include: "/opt/hole/nsd/blackhole.conf"
```
> (Переконайтеся, файл blackhole.conf містить IP-адреси ваших рекурсорів у provide-xfr).

## 🌐 5. Налаштування веб-сервера (Nginx і FastAPI)
### 5.1 Nginx
Видаляємо стандартний сайт і підключаємо наші:

```Bash
rm /etc/nginx/sites-enabled/default

ln -s /opt/hole/nginx/conf/blackhole /etc/nginx/sites-enabled/blackhole
ln -s /opt/hole/nginx/conf/no_money /etc/nginx/sites-enabled/no_money
ln -s /opt/hole/nginx/conf/partners /etc/nginx/sites-enabled/partners
```

Перевіряємо конфігурацію та перезапускаємо
```
nginx -t
systemctl restart nginx
```
> Порада: отримайте SSL-сертифікати за допомогою команди certbot --nginx -d connect.your-domain.com -d blackhole.your-domain.com.

### 5.2 Systemd-служба для Partner API (FastAPI)
Посилання на сервіс у системі:

```Bash
ln -s /opt/hole/hole-api.service /etc/systemd/system/hole-api.service
systemctl daemon-reload
systemctl enable hole-api.service
systemctl start hole-api.service
```

## ⏱ 6. Автоматизація (Cron, Sudoers, Logrotate)
### 6.1 Права на перезапуск демонів (Sudoers)
Оскільки скрипт watcher.py працює під користувачем hole, йому потрібні права на команди birdc та nsd-control.  
Виконайте visudo та додайте в кінці:

```Plaintext
hole ALL=(ALL) NOPASSWD: /usr/sbin/birdc configure, /usr/sbin/nsd-control reload, /usr/sbin/nsd-control notify
```
(У скриптах gen_bird.py та gen_nsd.py команди subprocess.run повинні викликати /usr/bin/sudo /usr/sbin/birdc...)

### 6.2 Ротація логів
Увімкніть ротацію Nginx (сигнали) та скриптів у системі:

```Bash
cat /opt/hole/logrotate/nginx-blocked >> /etc/logrotate.conf
cat /opt/hole/logrotate/hole-scripts >> /etc/logrotate.conf
```

### 6.3 Crontab (Запуск автоматики)
Відкрийте планувальник користувача hole: sudo -u hole crontab -e та вставте:

```Bash
# Виконуємо інтенсивний збір даних MISP/UABlacklist (раз на добу вночі)
30 3 * * * /opt/hole/venv/bin/python3 /opt/hole/scripts/main_collector.py

# Генеруємо ACL-списки для затверджених партнерів (BIRD peers, NSD acl)
0 1 * * * /opt/hole/venv/bin/python3 /opt/hole/scripts/gen_peers.py

# Наглядач БД: кожні 5 хвилин перевіряє зміни. Якщо є — запускає BIRD/NSD
*/5 * * * * /opt/hole/venv/bin/python3 /opt/hole/scripts/watcher.py > /dev/null 2>&1
```

## 🚀 7. Використання та перевірки
Перший запуск:
Увійдіть під обліковим записом hole і виконайте збір даних вручну, щоб заповнити базу даних:

```Bash
/opt/hole/venv/bin/python3 /opt/hole/scripts/main_collector.py
```

### Перевірка роботи:
- Дочекайтеся запуску watcher.py (або запустіть його вручну).
- **Перевірка маршрутів BIRD**: sudo birdc show route table blacklist_v4
- **Перевірка зони NSD**: sudo nsd-control zonestatus rpz.blackhole

### Партнерська програма та адмінка:
- **Сторінка заявки**: https://connect.your-domain.com/
- **Адмінка управління**: https://connect.your-domain.com/admin/ (Вхід за ADMIN_USER та ADMIN_PASSWORD з .env).

# 🎉 That's all folks! Система готова до роботи.
