# Reader permissions on Linux

FlashGBX needs read/write access to the GBxCart's USB serial device, usually `/dev/ttyUSB0`.

When access is denied, FlashGBX offers:

- **Temporary**: `chmod 0666` on the current device. Resets on replug or reboot.
- **Permanent**: writes `/etc/udev/rules.d/50-flashgbx.rules` with four USB IDs at `MODE="0666"`, then reloads udev.

The permanent option is supported and works. It makes those serial devices world-writable. On a single-user desktop that is usually acceptable. A tighter option is `TAG+="uaccess"`, which grants access only to the active local session user.

## Identify the reader

Plug the reader in and run:

```bash
lsusb
ls -l /dev/ttyUSB* /dev/ttyACM* 2>/dev/null
udevadm info -q property -n /dev/ttyUSB0 | grep -E 'ID_VENDOR_ID|ID_MODEL_ID'
```

Typical IDs:

| Reader | VID:PID |
|---|---|
| GBxCart RW / GBFlash | `1a86:7523` |
| GBxCart CDC mode | `16c0:27dd` |
| Joey Jr | `0483:5740` |
| GameBub | `1209:b010` |

## Install a scoped rule

For a GBxCart RW:

```bash
sudo scripts/install-udev.sh 1a86 7523
```

Or create the file manually:

```bash
sudo tee /etc/udev/rules.d/50-pbg3-cart.rules >/dev/null <<'EOF'
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ATTRS{idProduct}=="7523", TAG+="uaccess"
EOF

sudo udevadm control --reload-rules
sudo udevadm trigger --settle
```

Unplug and replug the reader.

## Verify

```bash
ls -l /dev/ttyUSB0
getfacl /dev/ttyUSB0
test -r /dev/ttyUSB0 && test -w /dev/ttyUSB0 && echo "access ok"
```

You want an ACL entry for your user with `rw-`, or the device writable by your user.

## Undo

```bash
sudo rm /etc/udev/rules.d/50-pbg3-cart.rules
sudo rm /etc/udev/rules.d/50-flashgbx.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --settle
```

Do not leave a permanent `MODE="0666"` rule if you care about other local users accessing the reader.
