<p align="right"><a href="README.md">English</a> · 中文</p>

<div align="center">

<img src="assets/logo-clay-eye.png" height="180" alt="RattleOS 麋鹿标志">

<h1>RattleOS</h1>

用 Rattle 从零写成的操作系统。

</div>

> <small>研究预览。欢迎任何形式的贡献。</small>

![RattleOS 启动画面](tests/screenshot.png)

RattleOS 是用 [Rattle](https://github.com/anthropics/rattle) 编写的 x86-64 操作系统，通过 QEMU 和 initramfs 启动。目前是研究预览。

## 在 Mac 上体验

从最新 Release 下载 `TryRattleOS-mac.zip`。解压后先执行 `xattr -c ./TryRattleOS.app`，再打开 `TryRattleOS.app`。QEMU 已经打包在应用里。

## 快速开始

需要 QEMU、GNU binutils、Python 3、Rattle 编译器和 Rattle 库源码。

```bash
export RATTLE_BIN=/path/to/rattle
export RATTLE_SRC=/path/to/rattle-src
./tools/build.sh
./tools/run-qemu.sh
```

也可以直接启动发行包：

```bash
qemu-system-x86_64 -m 512 -cpu max -kernel kernel32.elf -initrd initramfs.tar -serial stdio
```

可以试 `help`、`ls /bin`、`hello`、`cube`、`agent`、`nethttp`。

`agent` 读取 `/etc/agent.cfg`。默认 provider 是 DeepSeek，默认模型是 `deepseek-flash`。在运行中的系统里加上 `apiKey=<你的密钥>`。密钥不放进镜像。

## 许可

Apache-2.0，见 [LICENSE](LICENSE)。
