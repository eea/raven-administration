#!/bin/bash
set -e

# Function to handle signals
cleanup() {
    echo "Shutting down cron services..."
    kill -TERM $CRON_PID 2>/dev/null || true
    wait $CRON_PID 2>/dev/null || true
    exit 0
}

# Set up signal handlers
trap cleanup SIGTERM SIGINT

echo "Starting Raven Cron Services..."
echo "================================"

# Test database connection
echo "Testing database connection..."
python3 -c "
import os
from dotenv import load_dotenv
import psycopg2
load_dotenv()
try:
    conn = psycopg2.connect(os.environ.get('DB_URI'))
    conn.close()
    print('✅ Database connection successful')
except Exception as e:
    print(f'❌ Database connection failed: {e}')
    exit(1)
"

# Show mail configuration
echo "Checking mail configuration..."
python3 -c "
import os
from dotenv import load_dotenv
load_dotenv()
if os.environ.get('MAIL_METHOD', 'smtp').lower() == 'graph':
    print(f'✅ Graph API configured, sender: {os.environ.get(\"GRAPH_SENDER\")}')
else:
    smtp_server = os.environ.get('SMTP_SERVER', 'localhost')
    smtp_port = os.environ.get('SMTP_PORT', '25')
    print(f'✅ SMTP configured: {smtp_server}:{smtp_port}')
"

# Generate crontab based on environment variables
echo "Generating crontab from environment configuration..."

# Load specific environment variables from .env file
if [ -f /app/.env ]; then
    # Extract only CRON-related variables and remove carriage returns
    CRON_NOTIFICATIONS_ENABLED=$(grep -E "^CRON_NOTIFICATIONS_ENABLED" /app/.env | cut -d'=' -f2 | tr -d " '\"\r\n")
    CRON_NOTIFICATIONS_SCHEDULE=$(grep -E "^CRON_NOTIFICATIONS_SCHEDULE" /app/.env | cut -d'=' -f2- | tr -d "'\"\r")
    CRON_AGGREGATION_SCHEDULE=$(grep -E "^CRON_AGGREGATION_SCHEDULE" /app/.env | cut -d'=' -f2- | tr -d "'\"\r")
else
    # Kubernetes gives the settings as environment variables, which cron does not pass on
    # to its jobs. Write them where the jobs look, readable by this user only. They must not
    # go into the crontab: that is printed below, passwords and all.
    (umask 077 && python3 -c "
import os
from dotenv import set_key
open('/app/.env', 'w').close()
for name, value in os.environ.items():
    if name == 'DB_URI' or name.startswith(('CRON_', 'SMTP_', 'GRAPH_', 'MAIL_')):
        set_key('/app/.env', name, value)
")
fi

# Jobs write to this container's own output, so that 'docker logs' and the cluster's log
# collection show a failure. It used to go to files that nobody read.
JOB_OUTPUT=">> /proc/1/fd/1 2>&1"

cat > /tmp/crontab << 'EOF'
# RAVEN Cron Jobs - Generated from environment variables
EOF

# Add notifications email job if enabled
NOTIFICATIONS_ENABLED=${CRON_NOTIFICATIONS_ENABLED:-false}
NOTIFICATIONS_SCHEDULE=${CRON_NOTIFICATIONS_SCHEDULE:-"10 * * * *"}

if [ "$NOTIFICATIONS_ENABLED" = "true" ] || [ "$NOTIFICATIONS_ENABLED" = "1" ] || [ "$NOTIFICATIONS_ENABLED" = "yes" ] || [ "$NOTIFICATIONS_ENABLED" = "on" ]; then
    echo "# Run notifications - Schedule: $NOTIFICATIONS_SCHEDULE" >> /tmp/crontab
    echo "$NOTIFICATIONS_SCHEDULE cd /app && /usr/local/bin/python3 cron/email_when_missing.py $JOB_OUTPUT" >> /tmp/crontab
    echo "✅ Notifications job enabled with schedule: $NOTIFICATIONS_SCHEDULE"
else
    echo "⚠️  Notifications job disabled"
fi

# Add aggregation job (always enabled)
AGGREGATION_SCHEDULE=${CRON_AGGREGATION_SCHEDULE:-"30 2 * * *"}

echo "# Run aggregation - Schedule: $AGGREGATION_SCHEDULE" >> /tmp/crontab
echo "$AGGREGATION_SCHEDULE cd /app && /usr/local/bin/python3 cron/refresh_views.py $JOB_OUTPUT" >> /tmp/crontab
echo "✅ Aggregation job enabled with schedule: $AGGREGATION_SCHEDULE"

# Install the generated crontab
if [ -s /tmp/crontab ]; then
    crontab /tmp/crontab
    echo "✅ Crontab installed successfully"
    echo "Current crontab contents:"
    crontab -l | sed 's/^/  /'
else
    echo "⚠️  No cron jobs enabled - empty crontab"
    echo "" | crontab -
fi

# Start cron in foreground
echo "Starting cron daemon..."
cron -f &
CRON_PID=$!

echo "Cron services started successfully!"
echo "The jobs log to this output."
echo "================================"

# Keep the container running
wait $CRON_PID
