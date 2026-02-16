# RxOne telephony – systemd (like kia-g25-telephony)

Reference: on another setup you use:
```bash
sudo systemctl restart kia-g25-telephony
```

For RxOne telephony, use the same pattern with the `rxone-telephony` service.

## Install once

```bash
cd /opt/rxoneadminui/telephony
sudo cp rxone-telephony.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable rxone-telephony
sudo systemctl start rxone-telephony
```

## Restart (same idea as kia-g25-telephony)

```bash
sudo systemctl restart rxone-telephony
```

## Other commands

```bash
# Status
sudo systemctl status rxone-telephony

# Stop
sudo systemctl stop rxone-telephony

# Live logs
journalctl -u rxone-telephony -f
```

## User in the unit

The unit file uses `User=info` and `Group=info`. If your process must run as another user (e.g. `voiceagent`), edit the service file:

```bash
sudo nano /etc/systemd/system/rxone-telephony.service
```

Change `User=` and `Group=`, then:

```bash
sudo systemctl daemon-reload
sudo systemctl restart rxone-telephony
```
