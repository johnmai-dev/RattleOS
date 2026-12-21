<p align="right"><a href="README.md">English</a> · 中文</p>

<div align="center">

<img src="assets/logo-clay-eye.png" height="180" alt="RattleOS 麋鹿标志">

<h1>RattleOS</h1>

用 Rattle 从零写成的操作系统。

</div>

> <small>研究预览。欢迎任何形式的贡献。</small>

![RattleOS 服务器版](tests/screenshot.png)

![RattleOS 桌面版](tests/desktop.png)

RattleOS 是用 [Rattle](https://github.com/anthropics/rattle) 编写的 x86-64 操作系统，通过 QEMU 和 initramfs 启动。目前是研究预览。

## 快速开始

[v0.1.2 发行页](https://github.com/johnmai-dev/RattleOS/releases/tag/v0.1.2) 有两个 Mac 下载。服务器版打开控制台 shell，桌面版打开图形桌面。

- 服务器版：`TryRattleOS-server-mac.zip`
- 桌面版：`TryRattleOS-desktop-mac.zip`

解压其中一个，执行 `xattr -cr ./*.app`，再打开应用。

也可以用 QEMU 启动。服务器版：

```bash
qemu-system-x86_64 -m 512 -cpu max -vga std -kernel kernel32.elf -initrd initramfs.tar -serial stdio
```

桌面版：

```bash
qemu-system-x86_64 -m 512 -cpu max -vga std -kernel kernel32.elf -initrd initramfs.tar -append desktop
```

可以试 `help`、`ls /bin`、`hello`、`cube`、`agent`、`ping`、`curl`。

`agent` 读取 `/etc/agent.cfg`。默认 provider 是 DeepSeek，默认模型是 `deepseek-flash`。在运行中的系统里加上 `apiKey=<你的密钥>`。密钥不放进镜像。

## 许可

MIT，见 [LICENSE](LICENSE)。
