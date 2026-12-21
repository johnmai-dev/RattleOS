<p align="right">English · <a href="README.zh-CN.md">中文</a></p>

<div align="center">

<img src="assets/logo-clay-eye.png" height="180" alt="RattleOS moose logo">

<h1>RattleOS</h1>

A from-scratch operating system, written in Rattle.

</div>

> <small>Research preview. Contributions of any kind are welcome.</small>

![RattleOS server](tests/screenshot.png)

![RattleOS desktop](tests/desktop.png)

RattleOS is an x86-64 operating system written in [Rattle](https://github.com/anthropics/rattle). It boots in QEMU with an initramfs. Research preview.

## Quick start

The [v0.1.2 release](https://github.com/johnmai-dev/RattleOS/releases/tag/v0.1.2) has two Mac downloads. The server version opens the console shell. The desktop version opens the graphical desktop.

- Server: `TryRattleOS-server-mac.zip`
- Desktop: `TryRattleOS-desktop-mac.zip`

Unzip one of them, run `xattr -cr ./*.app`, then open the app.

You can also boot with QEMU. Server:

```bash
qemu-system-x86_64 -m 512 -cpu max -vga std -kernel kernel32.elf -initrd initramfs.tar -serial stdio
```

Desktop:

```bash
qemu-system-x86_64 -m 512 -cpu max -vga std -kernel kernel32.elf -initrd initramfs.tar -append desktop
```

Try `help`, `ls /bin`, `hello`, `cube`, `agent`, `ping`, `curl`.

`agent` reads `/etc/agent.cfg`. The default provider is DeepSeek and the default model is `deepseek-flash`. Add `apiKey=<your key>` in the running OS. The key is not in the image.

## License

MIT. See [LICENSE](LICENSE).
