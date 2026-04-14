# Black HOLE

## OS
Debian 12

## Необходимые пакеты (APT)
Routing: bird2
Web & SSL: nginx, certbot, python3-certbot-nginx.
DNS: nsd.
Database: mariadb-server (mysql-server) опционально.
Python Utils: python3 (>=3.11), python3-venv, python3-pip, curl, git.

sudo apt update && sudo apt dist-upgrade
sudo apt install -y \
    nginx \
    certbot \
    python3-certbot-nginx \
    bird2 \
    nsd \
    mariadb-server \
    python3.11 \
    python3-venv \
    python3-pip \
    curl \
    git

## Пути
mkdir -p /opt/hole

## Клонирование репозитория в директорию
git clone BLACKHOLE_REPOSITORY /opt/hole

## Python окружение
* python3 -m venv /opt/hole/venv
* source /opt/hole/venv/bin/activate
* pip install --upgrade pip
* pip install -r /opt/hole/requirements.txt

## Настройка
### MySQL/MariaDB:
- Не забудь запустить mysql_secure_installation (если устанавливается локально).
- Создать базу blackhole и юзера.
- Накатить структуру из файла sql/schema.sql 

### NGINX:
- Убираем дефолт конфиг
unlink /etc/nginx/sites-enabled/default

- Подключаем конфиги дыры
ln -s /opt/hole/nginx/conf/blackhole /etc/nginx/sites-enabled/blackhole
ln -s /opt/hole/nginx/conf/no_money /etc/nginx/sites-enabled/nomoney

- Получаем сертификаты через certbot --nginx.

### Logrotate:
Добавляем в конце файла /etc/logrotate.conf и перезапускаем:
include /opt/hole/logrotate/nginx-blocked

### BIRD:
В файле /etc/bird/bird.conf
- Комментируем протокол "static", он нам ни к селу, ни к городу
- В конце добавляем
include "/opt/hole/bird/bird_blackhole.conf";

### NSD:
- Добавляем в конец файла /etc/nsd/nsd.conf строку:
include: "/opt/hole/nsd/blackhole.conf"

### ENV:
Защити правами доступа, так как там пароли!!!!!
chmod 600 /opt/hole/.env  # Читать может только root

### Скрипты:
- В .env прописать пути к базе и всю остальную информацию.
- Запустить update_asn.py (первичная инициализация).
- Запустить collector.py (наполнение).
- Запустить генераторы.

### CRON:
- Прописать задания.
crontab -e

# Выполняем тяжелый сбор данных и обновление БД (Раз в сутки ночью)
30 3 * * * /opt/hole/venv/bin/python3 /opt/hole/scripts/main_collector.py

# Легкий демон: проверяет БД каждые 5 минут и дергает gen_nsd / gen_bird только если были изменения
*/5 * * * * /opt/hole/venv/bin/python3 /opt/hole/scripts/watcher.py > /dev/null 2>&1


### Список критических ASN (пример):
* Google: AS15169
* Cloudflare: AS13335
* Microsoft: AS8075
* Amazon: AS16509
* Facebook: AS32934
* Твои аплинки/пиры: (Добавь свои AS)


# Партнерка
### MySQL
- Накатить структуру из файла sql/partners.sql

### NGINX
ln -s /opt/hole/nginx/conf/partners /etc/nginx/sites-enabled/partners

### Systemd
ln -s /opt/hole/hole-api.service /etc/systemd/system/hole-api.service

### CRON:
0 1 * * * /opt/hole/venv/bin/python3 /opt/hole/scripts/gen_peers.py

# That's all folks!