<div align="center">

<img src="assets/logo-clay-eye.png" height="180" alt="RattleOS moose logo">

<h1>RattleOS</h1>

A from-scratch operating system, written in Rattle.

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

English · [中文](README.zh-CN.md)

</div>

![RattleOS boot screen](tests/screenshot.png)

RattleOS is an x86-64 operating system written in [Rattle](https://github.com/anthropics/rattle). It boots in QEMU with an initramfs. Research preview.

## Features

- Ring3 processes, ramfs, and user programs in `/bin`
- 2048×1536 console with a centered boot lockup
- `sh`: bash subset and common Unix tools
- e1000 networking, TCP client, and TLS 1.3
- `pi`: interactive coding agent
- Proved: `hello`, `bench`, `execer`. Unproved: `shell`, kernel

## Quick start

Needs QEMU, GNU binutils, Python 3, a Rattle compiler, and the Rattle library sources.

```bash
export RATTLE_BIN=/path/to/rattle
export RATTLE_SRC=/path/to/rattle-src
./tools/build.sh
./tools/run-qemu.sh
```

Or boot a release:

```bash
qemu-system-x86_64 -m 512 -cpu max -kernel kernel32.elf -initrd initramfs.tar -serial stdio
```

Try `help`, `ls /bin`, `hello`, `cube`, `pi`, `nethttp`.

`pi` reads `/etc/pi.cfg`. For DeepSeek, set `provider=deepseek`, `base_url=https://api.deepseek.com`, `model=deepseek-chat`, and `api_key`.

## License

Apache-2.0. See [LICENSE](LICENSE).
