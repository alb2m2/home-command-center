#!/bin/bash
# Backs up Home Assistant config to local secure storage (not accessible via Nextcloud)
# Stored in /mnt/nextcloud/backups/ha/ — host filesystem only, not mounted in Nextcloud container
DATE=$(date +%Y%m%d_%H%M)
BACKUP_DIR=/mnt/nextcloud/backups/ha
LOG=/mnt/nextcloud/backups/ha-backup.log

mkdir -p $BACKUP_DIR

# Create compressed archive of HA production config (skip large media dirs)
tar -czf $BACKUP_DIR/ha-backup-$DATE.tar.gz \
  --exclude='*/media' \
  --exclude='*.log' \
  --exclude='*__pycache__*' \
  -C /home/ha_mohit/ha-project/ha-config production 2>/dev/null

# Keep last 14 backups — delete oldest
ls -t $BACKUP_DIR/ha-backup-*.tar.gz 2>/dev/null | tail -n +15 | xargs rm -f

echo "[$DATE] HA backup saved to $BACKUP_DIR" >> $LOG
