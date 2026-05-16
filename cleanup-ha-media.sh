#!/bin/bash
# HA media cleanup — max 50GB, max 90 days
MEDIA_DIR=/mnt/nextcloud/ha-media
MAX_DAYS=90
MAX_SIZE_GB=50
LOG=/mnt/nextcloud/backups/media-cleanup.log
DATE=$(date +"%Y-%m-%d %H:%M")

# Delete files older than 90 days
find "$MEDIA_DIR" -type f -mtime +$MAX_DAYS -delete

# If still over 50GB, delete oldest files until under limit
while true; do
  USED_GB=$(du -sb "$MEDIA_DIR" 2>/dev/null | awk '{printf "%.1f", $1/1024/1024/1024}')
  USED_CHECK=$(du -sb "$MEDIA_DIR" 2>/dev/null | awk '{print int($1/1024/1024/1024)}')
  if [ "$USED_CHECK" -lt "$MAX_SIZE_GB" ]; then
    break
  fi
  OLDEST=$(find "$MEDIA_DIR" -type f -printf '%T+ %p\n' | sort | head -1 | awk '{print $2}')
  [ -z "$OLDEST" ] && break
  rm -f "$OLDEST"
done

FINAL_GB=$(du -sb "$MEDIA_DIR" 2>/dev/null | awk '{printf "%.1f", $1/1024/1024/1024}')
echo "[$DATE] Cleanup done — used: ${FINAL_GB}GB / ${MAX_SIZE_GB}GB (max ${MAX_DAYS} days)" >> $LOG
