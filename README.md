# Lenovo Yoga 300 FydeOS Revival

**Bringing an old convertible laptop back to life with FydeOS.**

The Lenovo Yoga 300-11IBR is a compact 2-in-1 laptop from the mid-2010s. Its Intel Pentium N3700, 4 GB of RAM and 64 GB of eMMC storage may struggle with demanding modern operating systems, but its touchscreen and 360-degree hinge still make it a useful device.

**Lenovo Yoga 300 FydeOS Revival** is an independent project aimed at giving this aging hardware a second life by restoring its convertible functionality. At its core is a custom hardware support service called **YogaService**.

FydeOS provides the operating system. YogaService restores the convertible features missing from the tested installation: automatic screen rotation, hinge-angle detection, and automatic disabling and re-enabling of the built-in keyboard and touchpad when switching between laptop and tablet configurations.

YogaService is a lightweight Python daemon that uses the laptop's existing accelerometers and Linux virtual input devices, without external Python dependencies or a custom kernel driver.

**Tested release:** YogaService v0.7 — automatic startup and operation after reboot have been verified on the device described below.

## Getting started

1. [Prepare the FydeOS host environment](#0-prepare-the-host-environment).
2. [Check the hardware and sensor interfaces](#1-check-the-hardware).
3. [Install and test YogaService manually](#2-install-and-test-manually).
4. [Optionally configure automatic startup](#3-optional-automatic-startup).

If FydeOS is already installed, enable Developer Mode and proceed to the hardware checks.

## Why FydeOS?

In 2026, FydeOS remains a practical choice for giving this particular Yoga a second life. In the author's experience, the Intel Slim edition offers a responsive and sufficiently capable environment for everyday use on the Pentium N3700 with 4 GB of RAM. Choosing an operating system is entirely up to the user; promoting or installing FydeOS is not the purpose of this project.

However, **FydeOS is currently required for YogaService as provided here**. The implementation relies on its input handling, screen rotation shortcut and, for automatic startup, its Upstart environment. Other operating systems have not been tested and may require a port.

For those who choose FydeOS, the recommended edition for the tested Braswell configuration is Intel Slim:

- [FydeOS for PC — Intel Slim download](https://fydeos.io/download/pc/intel-slim/)
- [Official FydeOS installation guide](https://fydeos.io/help/knowledge-base/installation-guides/fydeos-for-pc/install-fydeos-for-pc/)

This repository does not distribute FydeOS or provide an OS installation tutorial.

## Tested hardware and software

| Component | Configuration |
| --- | --- |
| Laptop | Lenovo Yoga 300-11IBR (80M1) |
| CPU | Intel Pentium N3700 (Braswell) |
| RAM | 4 GB |
| Storage | 64 GB eMMC |
| Operating system | FydeOS for PC, Intel Slim (64-bit) |
| Display accelerometer | BMA250E (`accel-display`) |
| Base accelerometer | BMC150 (`accel-base`) |
| Init system | Upstart |

Other models, operating systems and FydeOS releases have not been tested. Sensor numbering, axis mappings, input handling and startup events may differ.

## Features

- Detects laptop and tablet configurations from the two accelerometers.
- Automatically disables the built-in keyboard and touchpad when the display is folded back, and restores them in laptop mode.
- Rotates the display in all four directions while in tablet configuration.
- Preserves the last orientation when the device is lying flat or the sensor readings are ambiguous.
- Restores landscape orientation when returning to laptop mode.
- Uses hysteresis and consecutive readings to reduce unwanted mode changes and rotation.
- Accepts the two observed accelerometer output ranges (approximately 128 and 256 counts per g).
- Supports graceful shutdown, a single-instance lock, and optional diagnostic output.
- Can start automatically after login using the included Upstart job.

The touchscreen remains usable when the physical keyboard and touchpad are disabled. YogaService does **not** switch the FydeOS graphical interface into its native tablet UI.

## Why this project exists

On the tested Yoga, FydeOS detects the touchscreen, but its native auto-rotation mechanism reports no supported accelerometer. Both accelerometers are nevertheless readable through the Linux Industrial I/O (IIO) subsystem. YogaService bridges that gap in userspace.

## How it works

```text
Display accelerometer ----+
                          +--> YogaService --> Virtual tablet-mode switch
Base accelerometer -------+                |   (keyboard/touchpad control)
ACPI lid state -----------+                |
                                           +--> Virtual keyboard
                                                (screen rotation shortcut)
```

The daemon reads `in_accel_x_raw`, `in_accel_y_raw` and `in_accel_z_raw` from `/sys/bus/iio/devices/iio:device0` and `iio:device1`. The sensor vectors are normalized to accommodate the observed raw output ranges, and the hinge angle is estimated from their projections onto the respective hinge-rotation planes.

When the estimated angle is above 200 degrees and the lid is open, the daemon enters tablet configuration. When the angle is between 20 and 160 degrees, it returns to laptop configuration. Intermediate or invalid measurements retain the previous mode. The ACPI lid switch helps distinguish a closed laptop from a display folded back into tablet configuration.

A virtual input device emits `EV_SW / SW_TABLET_MODE` events. A separate virtual keyboard sends `Ctrl + Shift + Refresh` (Linux key code 173) to rotate the display. Rotation is calculated independently of hinge validity once tablet configuration has been established.

The implementation is hardware-specific: the axis mapping, raw-value filters and input event ABI reflect the tested machine.

## Repository contents

```text
yoga300-fydeos-revival/
├── README.md          # Project and service documentation
├── YogaService.py     # Working v0.7 Python daemon
├── yogaservice.conf   # Upstart job for automatic startup
├── LICENSE            # MIT License
└── .gitignore         # Excludes logs, caches and local files
```

## Requirements

- FydeOS for PC (Intel Slim on the tested N3700 configuration), with Developer Mode enabled and access to the host shell and `sudo`.
- Python 3 (standard library only; no pip packages required).
- Both accelerometers exposed through Linux IIO, in the expected order.
- A readable ACPI lid state and access to `/dev/uinput`.
- A working `Ctrl + Shift + Refresh` display rotation shortcut.
- For automatic startup: Upstart, a writable `/usr/local`, and the ability to install a job under `/etc/init`.

**Important:** The tested setup uses the FydeOS host shell, not the Linux/Crostini container. The service needs root privileges for its virtual input devices. Review the code before running it as root. Manual testing does not write to the root filesystem, but operation with root filesystem verification enabled has not been independently validated. The tested automatic-startup setup modifies the root filesystem; see the security note below before proceeding.

## 0. Prepare the host environment

The following instructions assume FydeOS is already installed and running. They prepare the host environment for YogaService, not the operating system itself.

### Optional hardware note: Braswell C-state freezes

On the author's Yoga, random system freezes observed with Linux-based operating systems were resolved by adding the following kernel boot parameter:

```text
intel_idle.max_cstate=1
```

If you experience similar freezes, consider this workaround. Apply it using the boot configuration appropriate to your installation, and verify it with `cat /proc/cmdline`. Limiting deep CPU idle states may increase power consumption. This is unrelated to YogaService: the daemon neither requires nor sets this parameter.

### Enable Developer Mode and open the host shell

Developer Mode is required for access to the FydeOS host shell and `sudo` on current FydeOS releases. It reduces system security; read the official documentation before enabling it. In the FydeOS Settings page, choose **FydeOS Settings → Enable Developer Mode**, then follow the prompts. UEFI boot is required by the official instructions.

- [Developer Mode overview and activation](https://fydeos.io/help/knowledge-base/developer-options/developer-mode/overview/)
- [FydeOS terminal basics](https://fydeos.io/help/knowledge-base/developer-options/developer-mode/terminal-basics-guide/)

Open Crosh with `Ctrl + Alt + T`, then enter:

```sh
shell
```

Confirm that Python and administrator access are available:

```sh
python3 --version
sudo -v
```

Use this **host shell**, not the Linux development environment (Crostini). Developer Mode is different from disabling root filesystem verification. Try the manual test without disabling root filesystem verification first. The original test system already had that protection disabled, so this configuration has not yet been verified. Automatic startup is a separate, optional step described later.

### Obtain the YogaService files

On this GitHub repository, select **Code → Download ZIP**, extract the archive in the FydeOS Files app, and locate the directory containing `YogaService.py` and `yogaservice.conf`. Alternatively, clone the repository if Git is available.

FydeOS may store the Downloads directory under an account-specific path rather than `~/Downloads`. If you cannot locate the extracted file in the host shell, use:

```sh
find /home/user /home/chronos -type f -name 'YogaService.py' 2>/dev/null
```

Change into the directory shown by the command (quote the path if it contains spaces). Do not copy another user's account-specific path from a guide.

Continue with the hardware checks below before running the daemon.

## 1. Check the hardware

In Crosh (`Ctrl + Alt + T`), enter `shell`. Verify the sensor order and device access:

```sh
for d in /sys/bus/iio/devices/iio:device*; do
    echo "$d"
    cat "$d/label" 2>/dev/null
    cat "$d/in_accel_scale" 2>/dev/null
done
ls -l /dev/uinput
cat /proc/acpi/button/lid/*/state
python3 --version
```

On the tested machine, `iio:device0` is `accel-display`, `iio:device1` is `accel-base`, and both report a scale of `0.076614`. Despite the reported scale, the base sensor sometimes produces raw stationary values around 256 rather than 128; v0.7 handles both ranges. If the sensor order or device interfaces differ, do not assume the script will work unchanged.

## 2. Install and test manually

Download or clone this repository and open the host shell in the directory containing its files. Install the daemon to the writable stateful partition:

```sh
sudo mkdir -p /usr/local/yogaservice
sudo install -m 644 YogaService.py /usr/local/yogaservice/YogaService.py
```

On the tested configuration, the native `iioservice` was stopped to avoid interference with the direct sensor reads. This can affect other devices and native sensor functionality. Check its status, and stop it for the test if running:

```sh
sudo status iioservice
sudo stop iioservice
```

If it is already stopped, skip the stop command. Disconnect external displays for the initial test. Start with the lid in the normal laptop position and the display in its normal landscape orientation.

```sh
sudo python3 /usr/local/yogaservice/YogaService.py --debug
```

Fold the display back, verify that the physical keyboard and touchpad are disabled, and rotate the device through its four orientations. Return to laptop configuration and check that input and landscape orientation are restored. Press `Ctrl+C` after returning to laptop configuration to stop the daemon safely.

For regular foreground use, omit `--debug`:

```sh
sudo python3 /usr/local/yogaservice/YogaService.py
```

To restore the native sensor service after stopping YogaService, run `sudo start iioservice` if it was running before the test.

## 3. Optional: automatic startup

Only proceed after a successful manual test. The supplied Upstart job was tested on the author's FydeOS installation. It starts after the `start-user-session` event, waits ten seconds, stops `iioservice`, and launches YogaService. It stops when the UI stops.

### Security note: root filesystem verification

**Root filesystem verification was disabled on the development and test machine.** The current automatic-startup method requires placing a custom Upstart job in `/etc/init`, which is part of the normally read-only, integrity-protected root filesystem. Disabling root filesystem verification allowed it to be temporarily remounted read-write so that the job could be installed. The Python daemon itself lives on the writable stateful partition under `/usr/local`.

Disabling this protection reduces system integrity guarantees. Remounting the root filesystem read-only afterward does **not** restore cryptographic verification. Developer Mode and root filesystem verification are distinct settings; neither should be confused with firmware Secure Boot.

The daemon does not itself modify the root filesystem, and manual startup may be possible with verification intact, although this has not yet been tested on a stock installation. Do not disable verification solely to try YogaService. If you choose the tested automatic-startup method, back up your data and consult the [official FydeOS root filesystem verification guide](https://fydeos.io/help/knowledge-base/developer-options/developer-mode/disable-rootfs-verification/) for your release. Do not re-enable verification over a modified root filesystem without a supported restoration procedure.

**Contributions welcome:** if you know a reliable way to run YogaService automatically while keeping root filesystem verification enabled (ideally without modifying the root filesystem at all), please open a pull request. A less invasive installation method is a priority for this project.

The following steps assume that a temporary read-write remount is supported by your existing configuration. If the remount fails, stop here and use manual startup instead.

From the repository directory:

```sh
sudo mount -o remount,rw /
```

Confirm the remount succeeded before installing the job:

```sh
mount | grep ' on / '
sudo install -m 644 yogaservice.conf /etc/init/yogaservice.conf
sudo mount -o remount,ro /
sudo initctl reload-configuration
```

Stop any foreground copy of YogaService first. With the device in normal laptop position and landscape orientation, start the job:

```sh
sudo start yogaservice
```

After approximately 15 seconds, inspect its status and log:

```sh
sudo status yogaservice
sudo tail -n 30 /var/log/yogaservice.log
```

The log should contain `YogaService v0.7 STARTED`. Check the convertible functions again, then reboot and confirm that the job starts automatically after login.

## Service management

| Command | Purpose |
| --- | --- |
| `sudo start yogaservice` | Start the daemon |
| `sudo stop yogaservice` | Stop the daemon |
| `sudo restart yogaservice` | Restart the daemon |
| `sudo status yogaservice` | Check the job status |
| `sudo tail -f /var/log/yogaservice.log` | Follow the service log |

Stopping YogaService attempts to restore the built-in keyboard and touchpad. To restore the native IIO service, start it separately with `sudo start iioservice` if appropriate. Restart YogaService only after restoring the normal landscape orientation; its internal rotation counter starts at zero.

## Uninstallation

Stop the job first. If the Upstart job was installed, remove it using a temporary read-write remount (only if supported), then restore the read-only mount:

```sh
sudo stop yogaservice
sudo mount -o remount,rw /
```

Proceed only if the remount succeeds:

```sh
sudo rm -f /etc/init/yogaservice.conf
sudo mount -o remount,ro /
sudo initctl reload-configuration
sudo rm -f /usr/local/yogaservice/YogaService.py
sudo start iioservice
```

If using manual startup only, stop the foreground daemon and remove the installed Python file; this does not require a root filesystem change. The log may be removed separately if no longer needed.

## Troubleshooting and known limitations

| Symptom | Explanation / workaround |
| --- | --- |
| Hinge angle is displayed as `---` | Gravity is nearly parallel to the hinge axis, or the readings are unstable. The last valid mode is retained. Tilt the device so the hinge axis is horizontal if a mode change is missed. |
| Screen rotates incorrectly | The shortcut-based implementation tracks sent commands rather than reading the actual display rotation. Stop the daemon, restore landscape manually, and restart it. Avoid manual rotation while the service is running. |
| A rotation takes multiple steps | The shortcut rotates by 90 degrees per invocation. v0.7 reduces the delay between invocations; it does not set an absolute angle directly. |
| Tablet UI does not appear | Intentional. The experimental UI-switching feature in v0.8 was abandoned because laptop and tablet UI modes store separate orientation settings, causing rotation desynchronization. |
| No mode change after startup or while holding the device sideways | A reliable hinge measurement may not be available. Start in normal laptop configuration and fold the device with the hinge roughly horizontal. |
| Native sensor functionality is missing | The Upstart job stops `iioservice`. Stop YogaService and restore `iioservice` if needed. |
| Service is missing after a system update | Root filesystem updates may remove the Upstart job. Check the installation and compatibility before reinstalling it. |

The native `chrome.system.display.setDisplayProperties()` API successfully rotated the internal display directly when called from the FydeOS Settings developer console. However, no supported, reliable bridge from the Python daemon to that API was established. The working release therefore uses virtual keyboard events and does not require a remote debugging port or changes to browser security policies.

Additional limitations:

- Reliable suspend/resume behavior and startup while already in tablet configuration have not been fully validated.
- Sensor I/O errors can terminate the daemon; the included Upstart job deliberately does not automatically respawn it, to avoid restarting with an incorrect rotation assumption.
- The script uses fixed IIO device indices and Linux input-event ioctl values for the tested platform. Porting requires validation.

## Project status

YogaService v0.7 is the working release of the hardware support daemon. Automatic rotation, keyboard/touchpad switching and post-reboot automatic startup were tested on the Lenovo Yoga 300-11IBR. Further testing on other hardware and software configurations is welcome. Please include your device model, FydeOS version, IIO sensor labels and relevant `--debug` output when reporting an issue. Remove personal paths or other identifying information from logs before sharing them.

## Contributions

Issues and pull requests are welcome. In particular, contributions that preserve root filesystem verification while enabling automatic startup, improve rotation synchronization, or extend compatibility to other convertible laptops or operating systems would be valuable. Please describe the hardware and software configuration used for testing and distinguish tested changes from proposed ones.

## AI-assisted development

This project was developed with the assistance of AI (ChatGPT), including Python implementation, troubleshooting, and documentation. The author tested the working release on physical hardware, including automatic screen rotation, keyboard/touchpad control and automatic startup after reboot. AI assistance does not imply that the code has been independently audited or tested on other configurations. Review the source and consider the security implications before running it with root privileges.

This is an independent project, not affiliated with Lenovo, FydeOS or the ChromiumOS project.
