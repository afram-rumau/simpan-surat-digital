[Unit]
Description=Simpan Surat Digital — Gunicorn (Django)
After=network.target mariadb.service mysql.service

[Service]
Type=simple
User=__SITE_USER__
Group=__SITE_USER__
WorkingDirectory=__APP_DIR__
EnvironmentFile=__APP_DIR__/.env
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
ExecStart=__APP_DIR__/venv/bin/gunicorn -c __APP_DIR__/deploy/cloudpanel/gunicorn.conf.py config.wsgi:application
Restart=always
RestartSec=3
PrivateTmp=true
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
