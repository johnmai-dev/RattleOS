<div align="center">

<img src="assets/logo-clay-eye.png" height="180" alt="RattleOS 麋鹿标志">

<h1>RattleOS</h1>

用 Rattle 从零写成的操作系统。

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

[English](README.md) · 中文

</div>

![RattleOS 启动画面](tests/screenshot.png)

RattleOS 是用 [Rattle](https://github.com/anthropics/rattle) 编写的 x86-64 操作系统，通过 QEMU 和 initramfs 启动。目前是研究预览。

## 特性

- Ring3 进程、ramfs，用户程序放在 `/bin`
- 2048×1536 控制台，启动时显示居中标志
- `sh`：bash 子集和常用 Unix 工具
- e1000 网络、TCP 客户端和 TLS 1.3
- `pi`：交互式编码助手
- 已证明：`hello`、`bench`、`execer`。未证明：`shell`、内核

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

可以试 `help`、`ls /bin`、`hello`、`cube`、`pi`、`nethttp`。

`pi` 读取 `/etc/pi.cfg`。使用 DeepSeek 时，设置 `provider=deepseek`、`base_url=https://api.deepseek.com`、`model=deepseek-chat` 和 `api_key`。

## 许可

Apache-2.0，见 [LICENSE](LICENSE)。
