[Unit]
Description=Simpan Surat Digital — Worker Pemindaian Antivirus
After=network.target mariadb.service mysql.service

[Service]
Type=simple
User=__SITE_USER__
Group=__SITE_USER__
WorkingDirectory=__APP_DIR__
EnvironmentFile=__APP_DIR__/.env
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
ExecStart=__APP_DIR__/venv/bin/python __APP_DIR__/manage.py scan_worker --interval 2
Restart=always
RestartSec=5
PrivateTmp=true
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
