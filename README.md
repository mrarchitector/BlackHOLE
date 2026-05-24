🌌 Blackhole Exchange System (ISP)
Комплексная система для интернет-провайдеров, предназначенная для автоматизации блокировок (BGP Blackholing и DNS RPZ) на основе списков MISP и UABlocklist, а также управления партнерскими подключениями и страницами-заглушками (Captive Portal).

📌 Архитектура
Сбор данных: Python-скрипты (Fetchers) скачивают данные, сверяют с белыми списками RIPE (ASN) и складывают в БД.

Генерация: Наблюдатель (Watcher) отслеживает изменения в БД и генерирует конфиги для BIRD и NSD.

Сетевые демоны: BIRD 2 анонсирует заблокированные IP на бордер-роутер (по BGP), NSD отдает зону блокировки (NXDOMAIN/CNAME) рекурсорам.

API и Партнерка: FastAPI бэкенд для автоматизации заявок на пиринг от других провайдеров.

Web-заглушки: Nginx-сервер обслуживает страницу блокировки ресурсов (по требованию закона) и Captive Portal "Нет денег".

🛠 1. Подготовка сервера
Рекомендуемая ОС: Debian 12 или Ubuntu 22.04/24.04. Все команды выполняются от пользователя root (или через sudo).

Обновляем систему и ставим пакеты:

Bash
apt update && apt dist-upgrade -y
apt install -y nginx certbot python3-certbot-nginx bird2 nsd mariadb-server \
               python3 python3-venv python3-pip curl git sudo
Создаем системного пользователя и директории:

Bash
useradd -m -s /bin/bash hole
mkdir -p /opt/hole/{scripts,logs,bird,nsd,nginx/pages,nginx/conf,api,logrotate}
chown -R hole:hole /opt/hole
🗄 2. Настройка Базы Данных (MariaDB/MySQL)
Запустите mysql_secure_installation (задайте пароль root, отключите удаленный доступ root).
Затем зайдите в консоль mysql -u root -p и выполните:

SQL
CREATE DATABASE blackhole CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'hole_user'@'localhost' IDENTIFIED BY 'ТВОЙ_СЛОЖНЫЙ_ПАРОЛЬ';
GRANT ALL PRIVILEGES ON blackhole.* TO 'hole_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
Импортируем структуру БД (предполагается, что файлы schema.sql и partners.sql лежат в папке /opt/hole/sql/):

Bash
mysql -u hole_user -p blackhole < /opt/hole/sql/schema.sql
mysql -u hole_user -p blackhole < /opt/hole/sql/partners.sql
🐍 3. Развертывание Python-окружения
Переключаемся на нашего пользователя и настраиваем виртуальное окружение:

Bash
su - hole
cd /opt/hole
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
exit # Возвращаемся в root
⚙️ 4. Конфигурация проекта
4.1 Переменные окружения (.env)
Скопируйте cp /opt/hole/.env.example /opt/hole/.env и отредактируйте:

Bash
nano /opt/hole/.env
Укажите пароли от БД, токены MISP/UABlocklist и логин/пароль для админки.
Важно: защитите файл:

Bash
chmod 600 /opt/hole/.env
chown hole:hole /opt/hole/.env
4.2 Настройка BIRD 2 (BGP)
Откройте /etc/bird/bird.conf:

Закомментируйте протокол static (если он включен по умолчанию).

В самый конец файла добавьте инклюд:

Plaintext
include "/opt/hole/bird/bird_blackhole.conf";
4.3 Настройка NSD (DNS RPZ)
Откройте /etc/nsd/nsd.conf и в конец файла добавьте:

Plaintext
include: "/opt/hole/nsd/blackhole.conf"
(Убедитесь, что сам файл blackhole.conf скопирован в /opt/hole/nsd/ и содержит IP-адреса ваших рекурсоров в provide-xfr).

🌐 5. Настройка Web (Nginx и FastAPI)
5.1 Nginx
Удаляем дефолтный сайт и подключаем наши:

Bash
rm /etc/nginx/sites-enabled/default

ln -s /opt/hole/nginx/conf/blackhole /etc/nginx/sites-enabled/blackhole
ln -s /opt/hole/nginx/conf/no_money /etc/nginx/sites-enabled/no_money
ln -s /opt/hole/nginx/conf/partners /etc/nginx/sites-enabled/partners

# Проверяем конфиг и перезапускаем
nginx -t
systemctl restart nginx
Совет: получите SSL-сертификаты с помощью certbot --nginx -d connect.your-domain.com -d blackhole.gcn.ua.

5.2 Systemd-служба для Partner API (FastAPI)
Симлинк сервиса в систему:

Bash
ln -s /opt/hole/hole-api.service /etc/systemd/system/hole-api.service
systemctl daemon-reload
systemctl enable hole-api.service
systemctl start hole-api.service
⏱ 6. Автоматизация (Cron, Sudoers, Logrotate)
6.1 Права на перезапуск демонов (Sudoers)
Так как скрипт watcher.py работает от юзера hole, ему нужны права на команды birdc и nsd-control.
Выполните visudo и добавьте в конец:

Plaintext
hole ALL=(ALL) NOPASSWD: /usr/sbin/birdc configure, /usr/sbin/nsd-control reload, /usr/sbin/nsd-control notify
(В скриптах gen_bird.py и gen_nsd.py команды subprocess.run должны вызывать /usr/bin/sudo /usr/sbin/birdc...)

6.2 Ротация логов
Подключите ротацию Nginx (сигналы) и скриптов в систему:

Bash
cat /opt/hole/nginx-blocked >> /etc/logrotate.conf
И создайте файл /etc/logrotate.d/hole-scripts:

Plaintext
/opt/hole/logs/hole_scripts.log {
    daily
    missingok
    rotate 14
    compress
    create 0640 hole hole
}
6.3 Crontab (Запуск автоматики)
Откройте планировщик пользователя hole: sudo -u hole crontab -e и вставьте:

Bash
# Выполняем тяжелый сбор данных MISP/UABlacklist (Раз в сутки ночью)
30 3 * * * /opt/hole/venv/bin/python3 /opt/hole/scripts/main_collector.py

# Генерируем ACL-списки для одобренных партнеров (BIRD peers, NSD acl)
0 1 * * * /opt/hole/venv/bin/python3 /opt/hole/scripts/gen_peers.py

# Смотритель БД: каждые 5 минут проверяет изменения. Если есть - дергает BIRD/NSD
*/5 * * * * /opt/hole/venv/bin/python3 /opt/hole/scripts/watcher.py > /dev/null 2>&1
🚀 7. Использование и проверки
Первичный запуск:
Зайдите под пользователем hole и выполните сбор данных вручную, чтобы заполнить БД:

Bash
/opt/hole/venv/bin/python3 /opt/hole/scripts/main_collector.py
Проверка работы:
Дождитесь запуска watcher.py (или запустите вручную).

Проверка маршрутов BIRD: sudo birdc show route table blacklist_v4

Проверка зоны NSD: sudo nsd-control zonestatus rpz.blackhole

Партнерка и Админка:

Страница заявки: https://connect.your-domain.com/

Админка управления: https://connect.your-domain.com/admin/ (Вход по ADMIN_USER и ADMIN_PASSWORD из .env).


🎉 That's all folks! Система готова к работе в Production.