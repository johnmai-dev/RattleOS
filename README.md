<p align="right">English · <a href="README.zh-CN.md">中文</a></p>

<div align="center">

<img src="assets/logo-clay-eye.png" height="180" alt="RattleOS moose logo">

<h1>RattleOS</h1>

A from-scratch operating system, written in Rattle.

</div>

> <small>Research preview. Contributions of any kind are welcome.</small>

![RattleOS boot screen](tests/screenshot.png)

RattleOS is an x86-64 operating system written in [Rattle](https://github.com/anthropics/rattle). It boots in QEMU with an initramfs. Research preview.

## Try on a Mac

Download `TryRattleOS-mac.zip` from the latest release, install QEMU with `brew install qemu`, then open `TryRattleOS.app`.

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
