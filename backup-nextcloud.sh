#!/bin/bash
BACKUP_DIR=/mnt/nextcloud/backups
DATE=$(date +%Y%m%d_%H%M)

docker exec nextcloud-db mysqldump -u nextcloud -p'0ayKZDCf96dqqL' nextcloud > $BACKUP_DIR/db_$DATE.sql

find $BACKUP_DIR -name '*.sql' -mtime +7 -delete

echo "[$DATE] Backup completado" >> $BACKUP_DIR/backup.log
