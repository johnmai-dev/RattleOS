<p align="right">English · <a href="README.zh-CN.md">中文</a></p>

<div align="center">

<img src="assets/logo-clay-eye.png" height="180" alt="RattleOS moose logo">

<h1>RattleOS</h1>

A from-scratch operating system, written in Rattle.

</div>

> <small>Research preview. Contributions of any kind are welcome.</small>

![RattleOS desktop](tests/desktop.png)

RattleOS is an x86-64 operating system written in [Rattle](https://github.com/anthropics/rattle). It boots in QEMU with an initramfs. Research preview.

## Quick start

Download `TryRattleOS-mac.zip` from the [v0.1.1 release](https://github.com/johnmai-dev/RattleOS/releases/tag/v0.1.1). Unzip it, run `xattr -cr ./TryRattleOS.app`, then open `TryRattleOS.app`.

You can also boot with QEMU:

```bash
qemu-system-x86_64 -m 512 -cpu max -vga none -device VGA,rombar=0 -kernel kernel32.elf -initrd initramfs.tar -serial stdio
```

Try `help`, `ls /bin`, `hello`, `cube`, `agent`, `ping`, `curl`.

`agent` reads `/etc/agent.cfg`. The default provider is DeepSeek and the default model is `deepseek-flash`. Add `apiKey=<your key>` in the running OS. The key is not in the image.

## License

MIT. See [LICENSE](LICENSE).
