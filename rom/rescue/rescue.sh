#!/sbin/busybox sh
# Go back to Android when nothing used the rescue system for 15 minutes.
# The computer keeps it alive with: touch /tmp/alive
touch /tmp/alive
while [ $(($(date +%s) - $(stat -c %Y /tmp/alive))) -lt 900 ]; do sleep 10; done
sync; restart
