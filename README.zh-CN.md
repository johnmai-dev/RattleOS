<p align="right"><a href="README.md">English</a> · 中文</p>

<div align="center">

<img src="assets/logo-clay-eye.png" height="180" alt="RattleOS 麋鹿标志">

<h1>RattleOS</h1>

用 Rattle 从零写成的操作系统。

</div>

> <small>研究预览。欢迎任何形式的贡献。</small>

![RattleOS 桌面](tests/desktop.png)

RattleOS 是用 [Rattle](https://github.com/anthropics/rattle) 编写的 x86-64 操作系统，通过 QEMU 和 initramfs 启动。目前是研究预览。

## 快速开始

从 [v0.1.1 发行页](https://github.com/johnmai-dev/RattleOS/releases/tag/v0.1.1) 下载 `TryRattleOS-mac.zip`。解压后先执行 `xattr -cr ./TryRattleOS.app`，再打开 `TryRattleOS.app`。

也可以用 QEMU 启动：

```bash
qemu-system-x86_64 -m 512 -cpu max -vga none -device VGA,rombar=0 -kernel kernel32.elf -initrd initramfs.tar -serial stdio
```

可以试 `help`、`ls /bin`、`hello`、`cube`、`agent`、`ping`、`curl`。

`agent` 读取 `/etc/agent.cfg`。默认 provider 是 DeepSeek，默认模型是 `deepseek-flash`。在运行中的系统里加上 `apiKey=<你的密钥>`。密钥不放进镜像。

## 许可

MIT，见 [LICENSE](LICENSE)。
